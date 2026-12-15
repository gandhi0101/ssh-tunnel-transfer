#!/usr/bin/env python3
"""Cliente gráfico de perfiles para respaldos PROD/QA."""
import json
from datetime import datetime
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk, simpledialog
import tempfile
import shlex
import re
from urllib.parse import quote

CONFIG = Path.home() / ".config/deploy-station/backup-profiles.json"
FIELDS = ["profile"] + [f"{side}_{field}" for side in ("prod", "qa")
                        for field in ("host", "user", "port", "dir")]

class Profiles(ttk.Frame):
    def __init__(self, parent, fields, path, changed=lambda: None, locked=lambda: False):
        super().__init__(parent)
        self.fields, self.path = fields, path
        self.changed, self.locked = changed, locked
        self.defaults = self.snapshot()
        self.items = {}
        self.current = ""
        style = ttk.Style(self)
        style.map("Profile.TCombobox",
                  foreground=[("readonly", "#172b47")],
                  fieldbackground=[("readonly", "#f7f9fc")],
                  selectforeground=[("readonly", "#172b47")],
                  selectbackground=[("readonly", "#f7f9fc")])
        self.combo = ttk.Combobox(self, state="readonly", width=1, style="Profile.TCombobox")
        self.combo.pack(side="left", fill="x", expand=True)
        self.combo.bind("<<ComboboxSelected>>", lambda _: self.select(self.combo.get()))
        for text, action in (("Nuevo", lambda: self.select("")), ("Guardar", self.save),
                             ("Eliminar", self.delete)):
            ttk.Button(self, text=text, width=0, command=action).pack(side="left", padx=(4,0))
        try:
            data = self.read()
        except (OSError, ValueError) as exc:
            messagebox.showerror("Perfiles", str(exc), parent=self)
            data = {}
        self.items = data
        self.apply(next(iter(data), "") if len(data)==1 else "")

    def snapshot(self):
        return {k:v.get() for k,v in self.fields.items() if k != "profile"}

    def read(self):
        if not self.path.exists():
            return {}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("profile"), str):
            data = {data["profile"].strip() or "Perfil importado": data}
        if not isinstance(data, dict) or not all(
            isinstance(v, dict) and k.strip() and all(isinstance(x,str) for x in v.values())
            for k,v in data.items()
        ):
            raise ValueError(f"Formato de perfiles inválido en {self.path}")
        return {name:{k:v[k] for k in self.defaults if k in v} for name,v in data.items()}

    def apply(self, name):
        self.current = name
        self.combo.configure(values=sorted(self.items, key=str.casefold))
        self.combo.set(name or "Sin perfil")
        for k,value in self.defaults.items():
            self.fields[k].set(self.items.get(name, {}).get(k,value))
        self.changed()
        self.baseline = self.snapshot()

    def select(self, name):
        self.combo.set(self.current or "Sin perfil")
        if self.locked():
            return messagebox.showinfo("Perfiles","Espera a que termine la operación.",parent=self)
        if self.snapshot()!=self.baseline and not messagebox.askyesno(
                "Perfiles","¿Descartar los cambios sin guardar?", parent=self):
            return
        self.apply(name)

    def commit(self, items, name):
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            if self.read()!=self.items:
                raise ValueError("Otro proceso cambió los perfiles. Vuelve a abrir la herramienta.")
            with tempfile.NamedTemporaryFile("w",dir=self.path.parent,delete=False,encoding="utf-8") as f:
                json.dump(items,f,ensure_ascii=False,indent=2)
            Path(f.name).replace(self.path)
        except (ValueError,OSError) as exc:
            return messagebox.showerror("Perfiles",str(exc),parent=self)
        self.items = items
        self.apply(name)

    def save(self):
        name = (simpledialog.askstring("Guardar perfil","Nombre del perfil",initialvalue=self.current,parent=self) or "").strip()
        if not name:
            return
        if name != self.current and name in self.items and not messagebox.askyesno(
                "Perfiles",f"¿Reemplazar el perfil «{name}»?",parent=self):
            return
        self.commit({**self.items,name:self.snapshot()},name)

    def delete(self):
        if self.current and not self.locked() and messagebox.askyesno(
                "Perfiles",f"¿Eliminar «{self.current}» y descartar sus cambios?",parent=self):
            self.commit({k:v for k,v in self.items.items() if k!=self.current},"")


class ClientWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SSH Toolkit · Respaldos")
        self.geometry("1040x640")
        self.minsize(800, 560)
        self.configure(bg="#edf2f8")
        self.vars = {key: tk.StringVar(self) for key in FIELDS}
        self._ui()

    def _ui(self):
        navy, ink, muted = "#14233b", "#172b47", "#526780"
        blue, line = "#215edd", "#d7e0ed"
        face = "DejaVu Sans"
        style = ttk.Style(self)
        style.theme_use("clam")
        for name in ("TEntry", "TCombobox"):
            style.configure(name, padding=(8, 5), bordercolor=line, fieldbackground="#f8fafd",
                            lightcolor="#f8fafd", darkcolor="#f8fafd", foreground=ink,
                            background="#f8fafd", arrowcolor=muted)
            style.map(name, bordercolor=[("focus", blue)])
        for name, bg, fg, hover in (
            ("TButton", "#eaf0fc", "#174da9", "#dce8ff"),
            ("Primary.TButton", blue, "white", "#184dbb"),
            ("Dark.TButton", navy, "#dbe6fa", "#293d5b"),
        ):
            style.configure(name, font=(face,-13,"bold"), padding=(9,9), borderwidth=0,
                            background=bg, foreground=fg, focuscolor=fg)
            style.map(name, background=[("active",hover)])

        def label(parent, text, size=13, color=ink, bold=False):
            return tk.Label(parent, text=text, bg=parent["bg"], fg=color, bd=0,
                            font=(face,-size,"bold" if bold else "normal"))

        header = tk.Frame(self, bg=navy, padx=22, pady=15)
        header.pack(fill="x")
        label(header,"Respaldos",22,"white",True).pack(side="left")

        body = tk.Frame(self,bg=self["bg"])
        body.pack(fill="both",expand=True,padx=16,pady=16)
        body.columnconfigure(0,weight=1,minsize=408)
        body.columnconfigure(1,weight=2,minsize=320)
        body.rowconfigure(0,weight=1)
        left = tk.Frame(body,bg="white",padx=18,pady=15)
        left.grid(row=0,column=0,sticky="nsew",padx=(0,14))
        left.columnconfigure(0,weight=1)
        label(left,"Perfil de conexión",17,bold=True).grid(row=0,column=0,sticky="w")
        profile = Profiles(left,self.vars,CONFIG)
        profile.grid(row=1,column=0,sticky="ew",pady=(8,0))

        for row, (key,title) in enumerate((("prod","Origen"),("qa","Destino")),2):
            left.rowconfigure(row,weight=1)
            box = tk.Frame(left,bg="white")
            box.grid(row=row,column=0,sticky="ew")
            box.columnconfigure(1,weight=1)
            tk.Frame(box,bg=line,height=1).grid(row=0,columnspan=2,sticky="ew",pady=(5,8))
            label(box,title,16,bold=True).grid(row=1,column=0,sticky="w")
            badge = label(box,"SSH",11,blue if key=="prod" else "#08745f",True)
            badge.configure(bg="#eaf1ff" if key=="prod" else "#dff6ee",padx=8,pady=3)
            badge.grid(row=1,column=1,sticky="w",padx=(8,0))
            for i,(suffix,text) in enumerate((("host","Servidor"),("user","Usuario"),("dir","Carpeta")),2):
                label(box,text,13,muted).grid(row=i,column=0,sticky="w",padx=(0,14))
                fields = tk.Frame(box,bg="white")
                fields.grid(row=i,column=1,sticky="ew",pady=(5,0))
                if suffix=="user":
                    ttk.Entry(fields,width=6,font=(face,-13),textvariable=self.vars[key+"_port"]).pack(side="right")
                    label(fields,"Puerto",13,muted).pack(side="right",padx=9)
                ttk.Entry(fields,width=1,font=(face,-13),textvariable=self.vars[key+"_"+suffix]).pack(side="left",fill="x",expand=True)

        actions = tk.Frame(left,bg="white")
        actions.grid(row=4,column=0,sticky="ew",pady=(8,0))
        for col,(text,mode) in enumerate((("↓  Descargar ZIP","download"),("Enviar a servidor","qa"))):
            actions.columnconfigure(col,weight=1,uniform="actions")
            ttk.Button(actions,text=text,style="Primary.TButton" if col else "TButton",
                       command=lambda m=mode:self.run(m)).grid(row=0,column=col,sticky="ew",padx=(col*5,5-col*5))

        right = tk.Frame(body,bg="#0e192b")
        right.grid(row=0,column=1,sticky="nsew")
        bar = tk.Frame(right,bg=navy,padx=14,pady=7)
        bar.pack(fill="x")
        label(bar,">_",16,"#80b4ff",True).pack(side="left",padx=(0,9))
        label(bar,"Actividad",15,"white",True).pack(side="left")
        ttk.Button(bar,text="Limpiar",style="Dark.TButton",command=self.clear).pack(side="right")
        self.log = tk.Text(right,width=1,height=1,bg=right["bg"],fg="#dbe8fa",font=("DejaVu Sans Mono",-13),
                           bd=0,highlightthickness=0,padx=16,pady=16,wrap="word",spacing2=4,spacing3=10)
        self.log.pack(fill="both",expand=True)
        self.log.tag_configure("time",foreground="#90a7c7")
        self.log.tag_configure("error",foreground="#ff978e")
        self.log.tag_configure("ok",foreground="#70e0be")
        self.write("Cliente listo. Sin conexión activa.")
        self.write("Descargar ZIP guarda el respaldo en ~/Downloads.")
        self.write("Enviar a servidor usa la carpeta de destino del perfil.")

    def clear(self):
        self.log.configure(state="normal")
        self.log.delete("1.0","end")
        self.log.configure(state="disabled")

    def write(self, s):
        self.log.configure(state="normal")
        self.log.insert("end",datetime.now().strftime("%H:%M:%S  "),"time")
        tag = "error" if s.startswith("ERROR") else "ok" if s.startswith(("Cliente","COMPLETADO")) else "info"
        self.log.insert("end",s+"\n",tag)
        self.log.see("end")
        self.log.configure(state="disabled")

class BackupOperations:
    def run(self, mode):
        values = {k:v.get().strip() for k,v in self.vars.items()}
        for side in (("prod","qa") if mode=="qa" else ("prod",)):
            role = "origen" if side=="prod" else "destino"
            if not (re.fullmatch(r"[\w.][\w.-]*",values[side+"_host"])
                    and re.fullmatch(r"[\w.][\w.-]*",values[side+"_user"])
                    and values[side+"_dir"]):
                return self.write(f"ERROR · Revisa servidor, usuario y carpeta de {role}.")
            port = values[side+"_port"]
            if not re.fullmatch("[0-9]{1,5}",port) or not 1<=int(port)<=65535:
                return self.write(f"ERROR · Indica un puerto válido de {role}.")
        self.write("Consultando el último ZIP en origen…")

        def remote(side, path):
            user, host, port = (values[side+"_"+k] for k in ("user","host","port"))
            return f"scp://{user}@{host}:{port}/" + quote(path.removeprefix("~/"))

        def work():
            host = values["prod_user"]+"@"+values["prod_host"]
            folder = values["prod_dir"]
            directory = '"$HOME"/'+shlex.quote(folder[2:]) if folder.startswith("~/") else shlex.quote(folder)
            cmd = f"cd -- {directory} && find . -maxdepth 1 -type f -name 'backup_full_*.zip' -printf '%T@ %f\\n' | sort -nr | head -n1 | cut -d' ' -f2-"
            result = subprocess.run(["ssh","-p",values["prod_port"],host,cmd],capture_output=True,text=True)
            name = result.stdout.rstrip("\n")
            if result.returncode or not name or "/" in name or "\n" in name:
                self.after(0,self.write,"ERROR: "+(result.stderr.strip() or "No se encontró un ZIP."))
                return
            self.after(0,self.write,"Encontrado: "+name)
            source = remote("prod",folder.rstrip("/")+"/"+name)
            if mode=="download":
                target = Path.home()/"Downloads"
                target.mkdir(exist_ok=True)
                args = ["scp",source,str(target/name)]
            else:
                args = ["scp","-3",source,remote("qa",values["qa_dir"].rstrip("/")+"/"+name)]
            result = subprocess.run(args,capture_output=True,text=True)
            self.after(0,self.write,"COMPLETADO" if not result.returncode else "ERROR: "+result.stderr.strip())
        def execute():
            try:
                work()
            except OSError as exc:
                self.after(0, self.write, "ERROR: " + str(exc))
        threading.Thread(target=execute,daemon=True).start()


class App(BackupOperations, ClientWindow):
    pass


class BackupPanel(BackupOperations, ttk.Frame):
    def __init__(self, parent, wizard):
        super().__init__(parent, style="Panel.TFrame", padding=(16, 4))
        self.wizard = wizard
        self.vars = {key: tk.StringVar(self) for key in FIELDS}
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, minsize=90)
        ttk.Label(self, text="Perfil de conexión", style="Field.TLabel").grid(row=0, sticky="w")
        self.profiles = Profiles(self,self.vars,CONFIG,locked=lambda:wizard.busy)
        self.profiles.grid(row=1,columnspan=2,sticky="ew")
        for row, key, title in ((2,"prod","Origen"), (7,"qa","Destino remoto")):
            ttk.Separator(self).grid(row=row, columnspan=2, sticky="ew", pady=5)
            ttk.Label(self, text=title, style="Section.TLabel").grid(row=row+1, columnspan=2, sticky="w")
            for offset, field, caption in ((2,"host","Servidor"),(3,"user","Usuario"),(4,"dir","Carpeta")):
                line = ttk.Frame(self, style="Panel.TFrame")
                line.grid(row=row+offset, columnspan=2, sticky="ew", pady=(2,0))
                ttk.Label(line, text=caption, width=9, style="Field.TLabel").pack(side="left")
                if field == "user":
                    ttk.Entry(line, width=6, textvariable=self.vars[key+"_port"]).pack(side="right")
                    ttk.Label(line, text="Puerto", style="Field.TLabel").pack(side="right", padx=8)
                ttk.Entry(line, width=1, textvariable=self.vars[key+"_"+field]).pack(fill="x", expand=True)
        self.actions = ttk.Frame(wizard, style="Panel.TFrame", padding=(22,12))
        self.actions.grid(row=3, column=0, sticky="ew")
        self.actions.grid_remove()
        ttk.Label(self.actions, text="Último ZIP de la carpeta de origen", style="Hint.TLabel").pack(side="left")
        ttk.Button(self.actions, text="Enviar a servidor", command=lambda:self.run("qa")).pack(side="right")
        ttk.Button(self.actions, text="Descargar a mi equipo", style="Primary.TButton",
                   command=lambda:self.run("download")).pack(side="right", padx=8)

    def run(self, mode):
        if self.wizard.busy:
            self.wizard._log("Hay una operación en curso.")
            return
        super().run(mode)

    def write(self, message):
        w = self.wizard
        w._log(message)
        if message.startswith("Consultando"):
            w.busy = True
            w.progreso.set_estado("Buscando", "Último respaldo", "activo", 0)
        elif message.startswith("Encontrado"):
            w.progreso.set_estado("Transfiriendo", "Copia del ZIP en curso", "activo")
        elif message.startswith(("ERROR", "COMPLETADO")):
            w.busy = False
            ok = message == "COMPLETADO"
            w.progreso.set_estado("Completado" if ok else "Error", "Consulta la actividad",
                                  "correcto" if ok else "error", 100 if ok else 0)

if __name__=="__main__": App().mainloop()

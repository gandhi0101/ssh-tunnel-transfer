#!/usr/bin/env python3
"""Generic SSH tunnel and project transfer wizard."""

import hashlib
import ipaddress
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import queue
import re
import shlex
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import posixpath
import tkinter as tk
import webbrowser
from pathlib import Path
from collections import deque
from tkinter import filedialog, font, messagebox, simpledialog, ttk


PROJECTS_DIR = Path.home() / "Downloads/projects"
PROJECTS = {
    "PHP 7.4": PROJECTS_DIR / "project-php74",
    "PHP 5.4": PROJECTS_DIR / "project-php54",
}
ASKPASS_ENV = "SSH_TUNNEL_TRANSFER_ASKPASS"

COLORES = {
    "fondo": "#eff3f8",
    "panel": "#ffffff",
    "borde": "#d8e1eb",
    "texto": "#18263b",
    "secundario": "#52647a",
    "campo": "#f7f9fc",
    "acento": "#ca402f",
    "acento_hover": "#ae3021",
    "acento_presionado": "#90281c",
    "foco": "#336cbd",
    "activo": "#265caa",
    "correcto": "#126b52",
    "error": "#ad3328",
    "cabecera": "#142137",
    "consola": "#101b2e",
    "borde_oscuro": "#334660",
    "texto_oscuro": "#e3ecf8",
    "secundario_oscuro": "#a5b6cc",
}


def configurar_estilos(ventana):
    c = COLORES
    estilo = ttk.Style(ventana)
    estilo.theme_use("clam")
    familia = "Segoe UI" if sys.platform == "win32" else font.nametofont("TkDefaultFont").actual("family")
    fija = "Consolas" if sys.platform == "win32" else font.nametofont("TkFixedFont").actual("family")
    normal = (familia, 10)
    negrita = (familia, 10, "bold")

    ventana.option_add("*TCombobox*Listbox.font", normal)
    ventana.option_add("*TCombobox*Listbox.background", c["panel"])
    ventana.option_add("*TCombobox*Listbox.foreground", c["texto"])
    ventana.option_add("*TCombobox*Listbox.selectBackground", c["activo"])
    ventana.option_add("*TCombobox*Listbox.selectForeground", c["panel"])

    estilo.configure("TFrame", background=c["fondo"])
    estilo.configure("Panel.TFrame", background=c["panel"])
    estilo.configure("Outline.TFrame", background=c["borde"])
    estilo.configure("Header.TFrame", background=c["cabecera"])
    estilo.configure("Console.TFrame", background=c["consola"])
    estilo.configure("ConsoleBorder.TFrame", background=c["borde_oscuro"])
    estilo.configure("TLabel", background=c["panel"], foreground=c["texto"], font=normal)
    estilo.configure("Section.TLabel", font=(familia, 13, "bold"))
    estilo.configure("DialogTitle.TLabel", font=(familia, 17, "bold"))
    estilo.configure("Field.TLabel", font=(familia, 9, "bold"))
    estilo.configure("Hint.TLabel", font=(familia, 9), foreground=c["secundario"])
    estilo.configure("HeaderTitle.TLabel", background=c["cabecera"], foreground=c["panel"], font=(familia, 22, "bold"))
    estilo.configure("HeaderHint.TLabel", background=c["cabecera"], foreground=c["secundario_oscuro"], font=(familia, 9, "bold"))
    estilo.configure("HeaderTarget.TLabel", background=c["cabecera"], foreground=c["texto_oscuro"], font=(fija, 12))
    estilo.configure("ConsoleTitle.TLabel", background=c["cabecera"], foreground=c["panel"], font=(familia, 13, "bold"))
    estilo.configure("Percent.TLabel", font=(fija, 18, "bold"))
    estilo.configure("TSeparator", background=c["borde"], bordercolor=c["borde"], lightcolor=c["borde"], darkcolor=c["borde"])

    for tono in ("secundario", "activo", "correcto", "error"):
        estilo.configure(f"{tono}.State.TLabel", font=negrita, foreground=c[tono])
        estilo.configure(
            f"{tono}.Horizontal.TProgressbar", background=c[tono],
            troughcolor=c["fondo"], bordercolor=c["fondo"], lightcolor=c[tono],
            darkcolor=c[tono], thickness=8,
        )

    for nombre in ("TEntry", "TCombobox"):
        estilo.configure(
            nombre, font=normal, padding=(9, 6), foreground=c["texto"],
            background=c["campo"], fieldbackground=c["campo"], bordercolor=c["borde"],
            lightcolor=c["campo"], darkcolor=c["campo"], arrowcolor=c["secundario"],
            selectbackground=c["activo"], selectforeground=c["panel"],
        )
        estilo.map(
            nombre, fieldbackground=[("readonly", c["campo"])],
            bordercolor=[("focus", c["foco"])], lightcolor=[("focus", c["foco"])],
            darkcolor=[("focus", c["foco"])],
        )

    estilo.configure(
        "TButton", font=negrita, padding=(13, 8), foreground=c["texto"],
        background=c["panel"], bordercolor=c["borde"], lightcolor=c["panel"],
        darkcolor=c["panel"], focuscolor=c["foco"], focusthickness=1,
    )
    estilo.map(
        "TButton", foreground=[("disabled", c["secundario"])],
        background=[("disabled", c["fondo"]), ("pressed", c["borde"]), ("active", c["campo"])],
        bordercolor=[("focus", c["foco"]), ("active", c["secundario"])],
    )
    estilo.configure(
        "Primary.TButton", background=c["acento"], foreground=c["panel"],
        bordercolor=c["acento"], lightcolor=c["acento"], darkcolor=c["acento"],
        focuscolor=c["panel"], padding=(20, 8),
    )
    estilo.map(
        "Primary.TButton",
        background=[("disabled", c["fondo"]), ("pressed", c["acento_presionado"]), ("active", c["acento_hover"])],
        bordercolor=[("disabled", c["borde"]), ("focus", c["foco"]), ("active", c["acento_hover"])],
        lightcolor=[("disabled", c["fondo"])], darkcolor=[("disabled", c["fondo"])],
    )
    estilo.configure(
        "Console.TButton", font=(familia, 9, "bold"), padding=(12, 5),
        background=c["cabecera"], foreground=c["texto_oscuro"], bordercolor=c["borde_oscuro"],
        lightcolor=c["cabecera"], darkcolor=c["cabecera"], focuscolor=c["texto_oscuro"],
    )
    estilo.map(
        "Console.TButton", foreground=[("disabled", c["secundario_oscuro"])],
        background=[("disabled", c["cabecera"]), ("active", c["borde_oscuro"])],
        bordercolor=[("focus", c["texto_oscuro"]), ("active", c["secundario_oscuro"])],
    )

    for nombre in ("TCheckbutton", "TRadiobutton"):
        estilo.configure(
            nombre, font=normal, foreground=c["texto"], background=c["panel"],
            indicatorcolor=c["panel"], bordercolor=c["secundario"], focuscolor=c["foco"],
        )
        estilo.map(
            nombre, background=[("active", c["campo"])],
            indicatorcolor=[("selected", c["activo"])],
        )

    estilo.configure(
        "TNotebook", background=c["panel"], bordercolor=c["borde"],
        lightcolor=c["panel"], darkcolor=c["panel"], borderwidth=0, tabmargins=(0, 0, 0, 0),
    )
    estilo.configure(
        "TNotebook.Tab", font=negrita, padding=(17, 9), background=c["campo"],
        foreground=c["secundario"], bordercolor=c["borde"], lightcolor=c["campo"],
        darkcolor=c["campo"], focuscolor=c["foco"],
    )
    estilo.map(
        "TNotebook.Tab", padding=[("selected", (17, 9))],
        background=[("selected", "#fcebe8"), ("active", c["fondo"])],
        foreground=[("selected", c["error"]), ("active", c["texto"])],
    )
    estilo.configure(
        "Vertical.TScrollbar", background=c["borde"], troughcolor=c["campo"],
        bordercolor=c["campo"], lightcolor=c["borde"], darkcolor=c["borde"],
        arrowcolor=c["secundario"], arrowsize=12,
    )
    estilo.map("Vertical.TScrollbar", background=[("active", "#c2cfdd")])
    estilo.configure(
        "Console.Vertical.TScrollbar", background=c["borde_oscuro"], troughcolor=c["consola"],
        bordercolor=c["consola"], lightcolor=c["borde_oscuro"], darkcolor=c["borde_oscuro"],
        arrowcolor=c["secundario_oscuro"], arrowsize=12,
    )
    estilo.map("Console.Vertical.TScrollbar", background=[("active", c["secundario"])])
    return fija


def campo(espacio, etiqueta, variable, fila, columna=0, ancho=1, margen=(0, 0)):
    ttk.Label(espacio, text=etiqueta, style="Field.TLabel").grid(
        row=fila, column=columna, columnspan=ancho, sticky="w", padx=margen, pady=(6, 3),
    )
    entrada = ttk.Entry(espacio, textvariable=variable, width=1)
    entrada.grid(row=fila + 1, column=columna, columnspan=ancho, sticky="ew", padx=margen)
    return entrada


class DeploymentForm(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, style="Panel.TFrame")
        self.version = tk.StringVar(self, value="Otra carpeta")
        self.source = tk.StringVar(self, value="")
        self.connection_mode = tk.StringVar(self, value="direct")
        self.host = tk.StringVar(self)
        self.user = tk.StringVar(self)
        self.remote_dir = tk.StringVar(self)
        self.target_key = tk.StringVar(self)
        self.agent_host = tk.StringVar(self)
        self.agent_port = tk.StringVar(self)
        self.agent_user = tk.StringVar(self)
        self.agent_key = tk.StringVar(self)
        self.make_backup = tk.BooleanVar(self, value=True)
        self.run_migrations = tk.BooleanVar(self, value=False)
        self.use_rsync = tk.BooleanVar(self, value=False)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, bg=COLORES["panel"], width=418, highlightthickness=0, yscrollincrement=16)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.contenido = ttk.Frame(self.canvas, style="Panel.TFrame", padding=(18, 12, 18, 14))
        self.contenido.columnconfigure(0, weight=1)
        self.ventana_canvas = self.canvas.create_window(0, 0, window=self.contenido, anchor="nw")
        self.contenido.bind("<Configure>", self._ajustar_desplazamiento)
        self.canvas.bind("<Configure>", self._ajustar_desplazamiento)

        self._build_project()
        self._build_destination()
        self._build_options()
        self._mode_changed()
        self._version_changed()

        ventana = self.winfo_toplevel()
        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            ventana.bind(evento, self._desplazar_con_rueda, add="+")
        ventana.bind("<FocusIn>", self._mostrar_control_en_foco, add="+")

    def _build_project(self):
        proyecto = ttk.Frame(self.contenido, style="Panel.TFrame")
        proyecto.grid(row=0, column=0, sticky="ew")
        proyecto.columnconfigure(0, weight=1)
        ttk.Label(proyecto, text="Proyecto local", style="Section.TLabel").grid(row=0, column=0, sticky="w")

        selector_version = ttk.Frame(proyecto, style="Panel.TFrame")
        selector_version.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(selector_version, text="Versión", style="Field.TLabel").pack(side="left", padx=(0, 12))
        version_box = ttk.Combobox(
            selector_version, textvariable=self.version, values=(*PROJECTS, "Otra carpeta"),
            state="readonly", width=16, font=ttk.Style(self).lookup("TCombobox", "font"),
        )
        version_box.pack(side="left")
        version_box.bind("<<ComboboxSelected>>", self._version_changed)

        self.source_entry = campo(proyecto, "Carpeta local", self.source, 2)
        self.source_entry.bind("<Configure>", self._mostrar_final_de_ruta)
        self.source_button = ttk.Button(proyecto, text="Elegir…", width=0, command=self._browse_source)
        self.source_button.grid(row=3, column=1, sticky="nsew", padx=(8, 0))

    def _build_destination(self):
        ttk.Separator(self.contenido).grid(row=1, column=0, sticky="ew", pady=9)
        destino = ttk.Frame(self.contenido, style="Panel.TFrame")
        destino.grid(row=2, column=0, sticky="ew")
        destino.columnconfigure(0, weight=3, uniform="destino")
        destino.columnconfigure(1, weight=2, uniform="destino")
        ttk.Label(destino, text="Estación de destino", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        modos = ttk.Frame(destino, style="Panel.TFrame")
        modos.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        for texto, modo in (("Directa", "direct"), ("Por agente SSH", "agent")):
            ttk.Radiobutton(
                modos, text=texto, variable=self.connection_mode, value=modo, command=self._mode_changed,
            ).pack(side="left", padx=(0, 15))

        campo(destino, "Servidor", self.host, 2, margen=(0, 10))
        campo(destino, "Usuario SSH", self.user, 2, columna=1)
        campo(destino, "Carpeta remota", self.remote_dir, 4, ancho=2)
        campo(destino, "Llave del destino (opcional)", self.target_key, 6, ancho=2)

        self.agent_frame = ttk.Frame(destino, style="Panel.TFrame")
        self.agent_frame.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self.agent_frame.columnconfigure(0, weight=3, uniform="agente")
        self.agent_frame.columnconfigure(1, weight=2, uniform="agente")
        ttk.Label(self.agent_frame, text="Agente SSH", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        campo(self.agent_frame, "Servidor del agente", self.agent_host, 1, margen=(0, 10))
        campo(self.agent_frame, "Puerto", self.agent_port, 1, columna=1)
        campo(self.agent_frame, "Usuario del agente", self.agent_user, 3, ancho=2)
        campo(self.agent_frame, "Llave del agente (opcional)", self.agent_key, 5, ancho=2)

    def _build_options(self):
        ttk.Separator(self.contenido).grid(row=3, column=0, sticky="ew", pady=9)
        opciones = ttk.Frame(self.contenido, style="Panel.TFrame")
        opciones.grid(row=4, column=0, sticky="ew")
        ttk.Label(opciones, text="Opciones de envío", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Checkbutton(opciones, text="Crear respaldo remoto antes de copiar", variable=self.make_backup).pack(anchor="w")
        ttk.Checkbutton(opciones, text="Revisar migraciones después de copiar", variable=self.run_migrations).pack(anchor="w", pady=(4, 0))
        ttk.Checkbutton(opciones, text="Usar rsync (requiere llave SSH)", variable=self.use_rsync).pack(anchor="w", pady=(4, 0))

    def _version_changed(self, _event=None):
        proyecto = PROJECTS.get(self.version.get())
        if proyecto is not None:
            self.source.set(str(proyecto))
        # La versión solo propone una carpeta; el usuario debe poder
        # modificarla o elegir otra aunque haya seleccionado PHP 5.4/7.4.
        self.source_entry.configure(state="normal")
        self.source_button.state(["!disabled"])
        self.after_idle(self._mostrar_final_de_ruta)

    def _mostrar_final_de_ruta(self, _evento=None):
        self.source_entry.xview_moveto(1)

    def _browse_source(self):
        seleccion = filedialog.askdirectory(
            initialdir=self.source.get() or str(PROJECTS_DIR), title="Selecciona la carpeta del proyecto", parent=self,
        )
        if seleccion:
            self.source.set(seleccion)
            self.source_entry.xview_moveto(1)

    def _mode_changed(self):
        if self.connection_mode.get() == "agent":
            self.agent_frame.grid()
        else:
            self.agent_frame.grid_remove()

    def _ajustar_desplazamiento(self, evento):
        if evento.widget is self.canvas:
            self.canvas.itemconfigure(self.ventana_canvas, width=evento.width)
        self.canvas.configure(scrollregion=self.canvas.bbox(self.ventana_canvas))
        if self.contenido.winfo_height() > self.canvas.winfo_height():
            self.scrollbar.grid()
        else:
            self.canvas.yview_moveto(0)
            self.scrollbar.grid_remove()

    def _desplazar_con_rueda(self, evento):
        control = self.winfo_containing(evento.x_root, evento.y_root)
        if not str(control).startswith(f"{self}.") or not self.scrollbar.winfo_ismapped():
            return
        if evento.num in (4, 5):
            pasos = -1 if evento.num == 4 else 1
        elif evento.delta:
            pasos = max(1, abs(evento.delta) // 120) * (-1 if evento.delta > 0 else 1)
        else:
            return
        self.canvas.yview_scroll(pasos * 2, "units")
        return "break"

    def _mostrar_control_en_foco(self, evento):
        if not str(evento.widget).startswith(f"{self.contenido}.") or not self.scrollbar.winfo_ismapped():
            return
        margen = 12
        inicio = evento.widget.winfo_rooty() - self.canvas.winfo_rooty()
        fin = inicio + evento.widget.winfo_height()
        alto = self.canvas.winfo_height()
        if inicio < margen:
            desplazamiento = inicio - margen
        elif fin > alto - margen:
            desplazamiento = fin - alto + margen
        else:
            return
        posicion = self.canvas.canvasy(0) + desplazamiento
        self.canvas.yview_moveto(posicion / self.contenido.winfo_height())


class TunnelPanel(ttk.Frame):
    ESTADOS = {
        "detenido": ("Detenido", "secundario"),
        "conectando": ("Conectando…", "activo"),
        "activo": ("Activo en esta computadora", "correcto"),
        "deteniendo": ("Deteniendo…", "activo"),
        "error": ("Interrumpido. Revisa Actividad.", "error"),
    }

    def __init__(self, parent, iniciar, detener, abrir):
        super().__init__(parent, style="Panel.TFrame", padding=(18, 13, 18, 16))
        self.columnconfigure(0, weight=1)
        self.host = tk.StringVar(self)
        self.ports = tk.StringVar(self)
        ttk.Label(self, text="Servicios de la estación", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        campo(self, "Host visto desde la estación", self.host, 2)
        campo(self, "Puertos remoto:local", self.ports, 4)
        ttk.Label(
            self, text="Separa los pares de puertos con comas.",
            style="Hint.TLabel", wraplength=355,
        ).grid(row=6, column=0, sticky="w", pady=(6, 14))
        ttk.Separator(self).grid(row=7, column=0, sticky="ew", pady=(0, 12))

        self.estado_etiqueta = ttk.Label(self)
        self.estado_etiqueta.grid(row=8, column=0, sticky="w")
        acciones = ttk.Frame(self, style="Panel.TFrame")
        acciones.grid(row=9, column=0, sticky="w", pady=(10, 0))
        self.iniciar = ttk.Button(acciones, text="Iniciar túnel", command=iniciar)
        self.iniciar.pack(side="left")
        self.detener = ttk.Button(acciones, text="Detener", command=detener)
        self.detener.pack(side="left", padx=6)
        self.abrir = ttk.Button(acciones, text="Abrir página", command=abrir)
        self.abrir.pack(side="left")
        self.set_estado("detenido")

    def set_estado(self, estado):
        self.estado = estado
        texto, tono = self.ESTADOS[estado]
        self.estado_etiqueta.configure(text=texto, style=f"{tono}.State.TLabel")
        self.iniciar.state(["!disabled" if estado in ("detenido", "error") else "disabled"])
        self.detener.state(["!disabled" if estado in ("conectando", "activo") else "disabled"])
        self.abrir.state(["!disabled" if estado == "activo" else "disabled"])


class DeploymentProgress(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, style="Outline.TFrame", padding=1)
        panel = ttk.Frame(self, style="Panel.TFrame", padding=(16, 10, 16, 12))
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(1, weight=1)
        ttk.Label(panel, text="Progreso de la operación", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        self.porcentaje = ttk.Label(panel, text="0 %", style="Percent.TLabel")
        self.porcentaje.grid(row=0, column=2, sticky="e")
        self.barra = ttk.Progressbar(panel, mode="determinate", maximum=100)
        self.barra.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(7, 9))
        self.estado = ttk.Label(panel)
        self.estado.grid(row=2, column=0, sticky="w", padx=(0, 10))
        self.detalle = ttk.Label(panel, style="Hint.TLabel", width=1)
        self.detalle.grid(row=2, column=1, columnspan=2, sticky="ew")
        self.set_estado("En espera", "Selecciona una acción para comenzar.", "secundario", 0)

    def set_estado(self, texto, detalle, tono, porcentaje=None):
        self.estado.configure(text=texto, style=f"{tono}.State.TLabel")
        self.barra.configure(style=f"{tono}.Horizontal.TProgressbar")
        self.porcentaje.configure(foreground=COLORES[tono])
        self.actualizar(porcentaje, detalle)

    def actualizar(self, porcentaje, detalle):
        if porcentaje is not None:
            self.barra.configure(value=porcentaje)
            self.porcentaje.configure(text=f"{porcentaje} %")
        self.detalle.configure(text=detalle)


class ActivityPanel(ttk.Frame):
    def __init__(self, parent, fuente_fija):
        super().__init__(parent, style="ConsoleBorder.TFrame", padding=1)
        c = COLORES
        encabezado = ttk.Frame(self, style="Header.TFrame", padding=(15, 8))
        encabezado.pack(fill="x", pady=(0, 1))
        ttk.Label(encabezado, text="Actividad", style="ConsoleTitle.TLabel").pack(side="left")
        self.copiar = ttk.Button(encabezado, text="Copiar registro", style="Console.TButton", command=self._copiar, state="disabled")
        self.copiar.pack(side="right")

        cuerpo = ttk.Frame(self, style="Console.TFrame")
        cuerpo.pack(fill="both", expand=True)
        self.registro = tk.Text(
            cuerpo, wrap="word", width=1, height=1, font=(fuente_fija, 10),
            bg=c["consola"], fg=c["texto_oscuro"], padx=15, pady=12, bd=0,
            highlightthickness=1, highlightbackground=c["consola"], highlightcolor=c["foco"],
            selectbackground=c["activo"], selectforeground=c["panel"], spacing1=2, spacing3=2,
        )
        scrollbar = ttk.Scrollbar(cuerpo, style="Console.Vertical.TScrollbar", command=self.registro.yview)
        self.registro.configure(yscrollcommand=scrollbar.set)
        self.registro.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=(0, 3), pady=3)
        self.registro.tag_configure("hora", foreground=c["secundario_oscuro"])
        self.registro.tag_configure("detalle", foreground=c["secundario_oscuro"], font=(fuente_fija, 10))
        self.registro.tag_configure("correcto", foreground="#8ce4bd")
        self.registro.tag_configure("error", foreground="#ff9e91")
        self.registro.insert("end", "Aún no hay actividad.\n")
        self.registro.insert("end", "Aquí aparecerán los resultados de cada operación.", "detalle")
        self.registro.configure(state="disabled")
        self.vacio = True
        self.aviso_copiado = None

    def escribir(self, mensaje, tono=None):
        mensaje = str(mensaje).rstrip()
        if not mensaje:
            return
        seguir = self.vacio or self.registro.yview()[1] >= 0.999
        self.registro.configure(state="normal")
        if self.vacio:
            self.registro.delete("1.0", "end")
            self.copiar.state(["!disabled"])
            self.vacio = False
        self.registro.insert("end", time.strftime("%H:%M:%S") + "  ", "hora")
        self.registro.insert("end", mensaje + "\n", tono or ())
        self.registro.configure(state="disabled")
        if seguir:
            self.registro.see("end")

    def _copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.registro.get("1.0", "end-1c").rstrip())
        self.copiar.configure(text="Registro copiado")
        if self.aviso_copiado is not None:
            self.after_cancel(self.aviso_copiado)
        self.aviso_copiado = self.after(1600, self._restaurar_copiar)

    def _restaurar_copiar(self):
        self.copiar.configure(text="Copiar registro")
        self.aviso_copiado = None


class DeploymentConfirmation(simpledialog.Dialog):
    def __init__(self, parent, resumen):
        self.resumen = resumen
        super().__init__(parent, title="Confirmar envío")

    def body(self, master):
        fondo = COLORES["panel"]
        self.configure(bg=fondo)
        master.configure(bg=fondo)
        panel = ttk.Frame(master, style="Panel.TFrame", padding=(17, 12, 17, 6))
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Enviar versión a la estación", style="DialogTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14),
        )
        for fila, (etiqueta, valor) in enumerate(self.resumen, start=1):
            ttk.Label(panel, text=etiqueta, style="Field.TLabel").grid(row=fila, column=0, sticky="nw", padx=(0, 16), pady=4)
            ttk.Label(panel, text=valor, wraplength=385).grid(row=fila, column=1, sticky="w", pady=4)
        fila_nota = len(self.resumen) + 1
        ttk.Separator(panel).grid(row=fila_nota, column=0, columnspan=2, sticky="ew", pady=10)
        ttk.Label(
            panel, style="Hint.TLabel", wraplength=480,
            text="Se excluyen .env y sus variantes, Git, pruebas, documentación y storage. "
            "Los archivos que solo existan en la estación se conservan.",
        ).grid(row=fila_nota + 1, column=0, columnspan=2, sticky="w")

    def buttonbox(self):
        acciones = ttk.Frame(self, style="Panel.TFrame", padding=(22, 4, 22, 16))
        acciones.pack(fill="x")
        enviar = ttk.Button(acciones, text="Confirmar envío", command=self.ok, style="Primary.TButton")
        enviar.pack(side="right")
        cancelar = ttk.Button(acciones, text="Cancelar", command=self.cancel)
        cancelar.pack(side="right", padx=(0, 8))
        self.initial_focus = cancelar
        cancelar.bind("<Return>", self.cancel)
        enviar.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def apply(self):
        self.result = True


def _copiar_error(dialogo, mensaje):
    dialogo.clipboard_clear()
    dialogo.clipboard_append(mensaje)
    dialogo.update()


def mostrar_error(ventana, titulo, mensaje, categoria="Error"):
    """Diálogo legible para mensajes SSH largos, con copia del diagnóstico."""
    dialogo = tk.Toplevel(ventana)
    dialogo.title(titulo)
    dialogo.transient(ventana)
    dialogo.resizable(False, False)
    panel = ttk.Frame(dialogo, style="Panel.TFrame", padding=(22, 18, 22, 16))
    panel.grid(sticky="nsew")
    correcto = "complet" in (categoria + titulo).lower()
    tono = COLORES["correcto"] if correcto else COLORES["error"]
    ttk.Label(panel, text="✓" if correcto else "!", style="DialogTitle.TLabel", foreground=tono, width=2).grid(row=0, column=0, padx=(0, 12))
    ttk.Label(panel, text=categoria, style="DialogTitle.TLabel", foreground=tono).grid(row=0, column=1, sticky="w")
    ttk.Separator(panel).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 14))
    ttk.Label(panel, text=mensaje, wraplength=500, justify="left", font=("TkDefaultFont", 11), foreground=COLORES["texto"]).grid(row=2, column=0, columnspan=2, sticky="w")
    acciones = ttk.Frame(panel, style="Panel.TFrame")
    acciones.grid(row=3, column=0, columnspan=2, sticky="e", pady=(16, 0))
    if len(mensaje) > 120 or "Detalle técnico" in mensaje:
        ttk.Button(acciones, text="Copiar detalle", command=lambda: _copiar_error(dialogo, mensaje)).pack(side="left", padx=(0, 8))
    ttk.Button(acciones, text="Cerrar", style="Primary.TButton" if not correcto else "TButton", command=dialogo.destroy).pack(side="left")
    dialogo.bind("<Escape>", lambda _event: dialogo.destroy())
    dialogo.grab_set()
    dialogo.update_idletasks()
    dialogo.geometry("+%d+%d" % (max(0, ventana.winfo_rootx() + (ventana.winfo_width() - dialogo.winfo_width()) // 2), max(0, ventana.winfo_rooty() + (ventana.winfo_height() - dialogo.winfo_height()) // 2)))
    dialogo.wait_window()


def pedir_secreto(prompt):
    """Pide una contraseña con alternador visible/oculto."""
    root = tk.Tk()
    configurar_estilos(root)
    root.withdraw()
    dialogo = tk.Toplevel(root)
    dialogo.title("Acceso al servidor")
    dialogo.transient(root)
    dialogo.attributes("-topmost", True)
    dialogo.resizable(False, False)
    resultado = {"valor": None}
    panel = ttk.Frame(dialogo, style="Panel.TFrame", padding=(20, 16))
    panel.grid(sticky="nsew")
    ttk.Label(panel, text="Acceso SSH", style="DialogTitle.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
    ttk.Label(panel, text=prompt, style="Hint.TLabel", wraplength=360).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
    secreto = tk.StringVar(dialogo)
    visible = tk.BooleanVar(dialogo, value=False)
    entrada = ttk.Entry(panel, textvariable=secreto, show="*", width=38)
    entrada.grid(row=2, column=0, sticky="ew")
    def alternar():
        entrada.configure(show="" if visible.get() else "*")
        ojo.configure(text="Ocultar" if visible.get() else "Mostrar")
    ojo = ttk.Checkbutton(panel, text="Mostrar", variable=visible, command=alternar)
    ojo.grid(row=2, column=1, padx=(8, 0))
    acciones = ttk.Frame(panel, style="Panel.TFrame")
    acciones.grid(row=3, column=0, columnspan=2, sticky="e", pady=(14, 0))
    def aceptar(_event=None):
        resultado["valor"] = secreto.get()
        dialogo.destroy()
    def cancelar(_event=None):
        dialogo.destroy()
    ttk.Button(acciones, text="Cancelar", command=cancelar).pack(side="left", padx=(0, 8))
    ttk.Button(acciones, text="Aceptar", style="Primary.TButton", command=aceptar).pack(side="left")
    entrada.bind("<Return>", aceptar)
    entrada.bind("<Escape>", cancelar)
    dialogo.protocol("WM_DELETE_WINDOW", cancelar)
    dialogo.grab_set()
    dialogo.update_idletasks()
    dialogo.lift()
    dialogo.focus_force()
    dialogo.geometry("+%d+%d" % (max(0, (root.winfo_screenwidth() - dialogo.winfo_width()) // 2), max(0, (root.winfo_screenheight() - dialogo.winfo_height()) // 2)))
    entrada.focus_set()
    dialogo.wait_window()
    root.destroy()
    return resultado["valor"]


def pedir_secreto_en_ventana(parent, prompt):
    """Versión integrada del diálogo de contraseña para la ventana principal."""
    dialogo = tk.Toplevel(parent)
    dialogo.title("Acceso SSH")
    dialogo.transient(parent)
    dialogo.attributes("-topmost", True)
    dialogo.resizable(False, False)
    valor = {"texto": None}
    panel = ttk.Frame(dialogo, style="Panel.TFrame", padding=(22, 18))
    panel.grid(sticky="nsew")
    ttk.Label(panel, text="Acceso SSH", style="DialogTitle.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
    ttk.Label(panel, text=prompt, style="Hint.TLabel", wraplength=390).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 9))
    secreto = tk.StringVar(dialogo)
    visible = tk.BooleanVar(dialogo, value=False)
    entrada = ttk.Entry(panel, textvariable=secreto, show="*", width=40)
    entrada.grid(row=2, column=0, sticky="ew")
    ttk.Checkbutton(panel, text="Mostrar", variable=visible, command=lambda: entrada.configure(show="" if visible.get() else "*")).grid(row=2, column=1, padx=(9, 0))
    acciones = ttk.Frame(panel, style="Panel.TFrame")
    acciones.grid(row=3, column=0, columnspan=2, sticky="e", pady=(16, 0))
    def aceptar(_event=None):
        valor["texto"] = secreto.get()
        dialogo.destroy()
    def cancelar(_event=None):
        dialogo.destroy()
    ttk.Button(acciones, text="Cancelar", command=cancelar).pack(side="left", padx=(0, 8))
    ttk.Button(acciones, text="Aceptar", style="Primary.TButton", command=aceptar).pack(side="left")
    entrada.bind("<Return>", aceptar)
    entrada.bind("<Escape>", cancelar)
    dialogo.protocol("WM_DELETE_WINDOW", cancelar)
    dialogo.grab_set()
    dialogo.update_idletasks()
    dialogo.lift()
    dialogo.focus_force()
    entrada.focus_set()
    dialogo.wait_window()
    return valor["texto"]


def askpass_main():
    """SSH launches this same script to show a password dialog."""
    prompt = sys.argv[1] if len(sys.argv) > 1 else "Contraseña SSH"
    answer = pedir_secreto(prompt)
    if answer is None:
        return 1
    sys.stdout.write(answer + "\n")
    sys.stdout.flush()
    return 0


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


class BackupOperations:
    def route(self, values, side):
        host, port, user = (values[side+"_"+k] for k in ("host","port","user"))
        label = "Origen" if side=="prod" else "Destino"
        base = ["ssh","-o","ServerAliveInterval=15"]
        address = values[side+"_lan"]
        if values[side+"_prefer"] == "1" and address:
            ip, _, local_port = address.partition(":")
            local_port = local_port or "22"
            addr = ipaddress.IPv4Address(ip)
            if not any(addr in ipaddress.ip_network(net) for net in
                       ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")) or not (
                       re.fullmatch("[0-9]{1,5}",local_port) and 1<=int(local_port)<=65535):
                raise ValueError(f"{label} · Revisa la IPv4 privada y el puerto LAN.")
            alias = host if int(port)==22 else f"[{host}]:{int(port)}"
            lan = base + ["-o","HostKeyAlias="+alias,"-o","StrictHostKeyChecking=yes",
                          "-o","UpdateHostKeys=no","-o","BatchMode=yes","-o","ConnectTimeout=3",
                          "-o","ControlPath=none","-o","ProxyCommand=none",
                          "-p",local_port,user+"@"+ip]
            try:
                probe = subprocess.run(lan+["true"],capture_output=True,timeout=6)
                if probe.returncode==0:
                    self.after(0,self.write,f"{label} · LAN verificada · {ip}:{local_port}")
                    return lan
            except subprocess.TimeoutExpired:
                pass
            self.after(0,self.write,f"{label} · No se pudo validar la conexión LAN. Usando el servidor configurado.")
        self.after(0,self.write,f"{label} · SSH · {host}:{port}")
        return base + ["-p",port,user+"@"+host]

    def run(self, mode):
        values = {k:v.get().strip() for k,v in self.vars.items()}
        pipeline = mode == "qa" and self.keep_local.get()
        if values["workers"] not in ("1","2","4","8") or values["block"] not in ("16","32","64","128"):
            return self.write("ERROR · Selecciona sesiones y tamaño de bloque válidos.")
        sides = {"upload": ("qa",), "download": ("prod",), "qa": ("prod","qa")}
        for side in sides[mode]:
            role = "origen" if side=="prod" else "destino"
            if not (re.fullmatch(r"[\w.][\w.-]*",values[side+"_host"])
                    and re.fullmatch(r"[\w.][\w.-]*",values[side+"_user"])
                    and values[side+"_dir"]):
                return self.write(f"ERROR · Revisa servidor, usuario y carpeta de {role}.")
            port = values[side+"_port"]
            if not re.fullmatch("[0-9]{1,5}",port) or not 1<=int(port)<=65535:
                return self.write(f"ERROR · Indica un puerto válido de {role}.")
        local = None
        if mode == "upload":
            selected = filedialog.askopenfilename(parent=self, title="Subir ZIP al servidor",
                                                  filetypes=[("Archivo ZIP", "*.zip *.ZIP")])
            if not selected:
                return
            local = Path(selected)
            if not local.is_file() or local.suffix.lower() != ".zip":
                return self.write("ERROR · Selecciona un archivo ZIP local.")
            if not messagebox.askyesno("Confirmar subida",
                    f"Subir {local.name} a {values['qa_host']}\n{values['qa_dir']}\n\n"
                    "Si existe un archivo con el mismo nombre, se reemplazará tras verificar SHA-256.",
                    parent=self):
                return
        self.write("Consultando el ZIP local…" if local else "Consultando el último ZIP en origen…")

        routes = {}
        def ssh(side, command):
            return routes[side]+[command]

        def folder(side):
            path = values[side+"_dir"]
            return '"$HOME"/'+shlex.quote(path[2:]) if path.startswith("~/") else shlex.quote(path)

        def work():
            for side in sides[mode]:
                routes[side] = self.route(values,side)
            def source(script):
                if local:
                    return ["bash", "-c", script]
                return ssh("prod", "cd -- " + folder("prod") + " && " + script)

            if local:
                name, total = local.name, local.stat().st_size
            else:
                cmd = r"find . -maxdepth 1 -type f -name 'backup_full_*.zip' -printf '%T@ %s %f\n' | sort -nr | head -n1 | cut -d' ' -f2-"
                result = subprocess.run(source(cmd),capture_output=True,text=True)
                size, _, name = result.stdout.rstrip("\n").partition(" ")
                if result.returncode or not size.isdigit() or not name.startswith("backup_full_") or "/" in name or "\n" in name:
                    raise OSError(result.stderr.strip() or "No se encontró un ZIP.")
                total = int(size)
            if not total:
                raise OSError("El ZIP está vacío.")
            self.after(0,self.write,f"Encontrado: {name} ({total:,} bytes)")
            workers = int(values["workers"])
            block = int(values["block"]) * 1024**2
            count = (total + block - 1) // block
            filename = shlex.quote(name)
            input_file = shlex.quote(str(local)) if local else filename
            self.after(0,self.write,"Calculando SHA-256 en origen para identificar la copia…")

            def check(args):
                r = subprocess.run(args,capture_output=True,text=True)
                if r.returncode:
                    raise OSError(r.stderr.strip() or "No se pudo verificar el respaldo.")
                return r.stdout.strip()

            digest = check(source("sha256sum < "+input_file)).split(" ")[0]
            if not re.fullmatch("[a-f0-9]{64}",digest):
                raise OSError("SHA-256 de origen inválido.")
            if mode=="download":
                target = Path.home()/"Downloads"
                target.mkdir(exist_ok=True)
                directory = shlex.quote(str(target))
            else:
                directory = folder("qa")

            def destination(script):
                cmd = f"set -e; umask 077; cd -- {directory}; " + script
                return ["bash","-c",cmd] if mode=="download" else ssh("qa",cmd)

            # Blocks go directly to their final offsets. Only completed ranges get markers.
            key = hashlib.sha256(name.encode()).hexdigest()[:16]
            cache = f".backup-{key}-{digest}-{block}"
            partial = cache+"/data"
            markers = check(destination(
                f'mkdir -p {cache}; test ! -L {cache}; test ! -L {partial}; '
                f'if test ! -f {partial}; then rm -f {cache}/ok.*; touch {partial}; fi; '
                f"find {cache} -type f -name 'ok.*' -printf '%f\\n'"))
            done = {int(x[3:]) for x in markers.splitlines() if re.fullmatch(r"ok\.\d+",x) and int(x[3:])<count}
            def length(i):
                return min(block,total-i*block)
            pending = deque(i for i in range(count) if i not in done)
            self.resumed = sum(length(i) for i in done)
            self.sent = self.resumed
            self.completed = len(done)
            self.count = count
            self.lanes = [0]*min(workers,len(pending))
            self.downloaded = 0
            self.pipeline = pipeline
            self.after(0,self.write,f"{len(done)} de {count} bloques recuperados. Sesiones activas: {len(self.lanes)}.")
            self.after(0,self.begin_meter,total)
            lock = threading.Lock()
            stop = threading.Event()

            def worker(lane, single=None):
                while not stop.is_set():
                    with lock:
                        if single is not None:
                            i = single
                        elif not pending:
                            return
                        else:
                            i = pending.popleft()
                    size = length(i)
                    options = f"bs=1M iflag=skip_bytes,count_bytes skip={i*block} count={size} status=none"
                    if pipeline:
                        read = ["dd", "if="+str(staging), *options.split()]
                    else:
                        read = source(f"dd if={input_file} "+options)
                    write = destination(f"dd of={partial} bs=1M oflag=seek_bytes seek={i*block} conv=notrunc status=none")
                    for attempt in range(3):
                        copied = 0
                        try:
                            with tempfile.TemporaryFile() as err, subprocess.Popen(
                                    write,stdin=subprocess.PIPE,stderr=err) as dst:
                                with dst.stdin, subprocess.Popen(read,stdout=subprocess.PIPE,stderr=err) as src:
                                    with src.stdout:
                                        while chunk := src.stdout.read1(256*1024):
                                            if copied+len(chunk)>size:
                                                raise OSError("Bloque demasiado grande.")
                                            dst.stdin.write(chunk)
                                            copied += len(chunk)
                                            with lock:
                                                self.sent += len(chunk)
                                                self.lanes[lane] += len(chunk)
                                if dst.wait() or src.returncode or copied!=size:
                                    err.seek(0)
                                    raise OSError(err.read().decode(errors="replace") or "Bloque incompleto.")
                            check(destination(f"touch {cache}/ok.{i}"))
                            with lock:
                                self.completed += 1
                            break
                        except OSError as exc:
                            with lock:
                                self.sent -= copied
                            if attempt==2:
                                stop.set()
                                raise
                            self.after(0,self.write,f"Reintentando bloque {i+1} · {exc}")
                            if stop.wait(attempt+1):
                                return
                    if single is not None:
                        return

            with ThreadPoolExecutor(max_workers=workers) as pool:
                if pipeline:
                    downloads = Path.home()/"Downloads"
                    downloads.mkdir(exist_ok=True)
                    final = downloads/name
                    scratch = downloads/cache
                    scratch.mkdir(mode=0o700,exist_ok=True)
                    staging = scratch/"data"
                    if scratch.is_symlink() or staging.is_symlink():
                        raise OSError("Ruta temporal no válida.")
                    if final.exists():
                        if final.is_symlink() or check(["sha256sum",str(final)]).split()[0]!=digest:
                            raise OSError(f"Ya existe otro archivo en {final}. Muévelo antes de continuar.")
                        staging = final
                    elif not staging.exists():
                        for marker in scratch.glob("ok.[0-9]*"):
                            marker.unlink()
                        staging.touch(mode=0o600,exist_ok=False)

                    def download(i):
                        marker = scratch/f"ok.{i}"
                        size = length(i)
                        if staging == final or marker.is_file():
                            with lock:
                                self.downloaded += size
                            return i
                        args = source(f"dd if={input_file} bs=1M iflag=skip_bytes,count_bytes skip={i*block} count={size} status=none")
                        for attempt in range(3):
                            copied = 0
                            try:
                                with staging.open("r+b") as out, tempfile.TemporaryFile() as err, subprocess.Popen(
                                        args,stdout=subprocess.PIPE,stderr=err) as proc:
                                    out.seek(i*block)
                                    with proc.stdout:
                                        while chunk := proc.stdout.read1(256*1024):
                                            if copied+len(chunk)>size:
                                                raise OSError("Bloque de origen demasiado grande.")
                                            out.write(chunk)
                                            copied += len(chunk)
                                            with lock:
                                                self.downloaded += len(chunk)
                                    if proc.wait() or copied!=size:
                                        err.seek(0)
                                        raise OSError(err.read().decode(errors="replace") or "Descarga incompleta.")
                                marker.touch()
                                return i
                            except OSError:
                                with lock:
                                    self.downloaded -= copied
                                if attempt==2:
                                    raise
                                time.sleep(attempt+1)

                    lanes = queue.Queue()
                    for lane in range(len(self.lanes)):
                        lanes.put(lane)

                    def upload(i):
                        lane = lanes.get()
                        try:
                            worker(lane,i)
                        finally:
                            lanes.put(lane)

                    jobs = []
                    with ThreadPoolExecutor(max_workers=workers) as readers:
                        reads = [readers.submit(download,i) for i in range(count)]
                        try:
                            for future in as_completed(reads):
                                i = future.result()
                                if i not in done and not stop.is_set():
                                    jobs.append(pool.submit(upload,i))
                        except Exception:
                            for future in reads:
                                future.cancel()
                            raise
                    if staging != final:
                        if check(["sha256sum",str(staging)]).split()[0]!=digest:
                            for i in range(count):
                                (scratch/f"ok.{i}").unlink(missing_ok=True)
                            raise OSError("SHA-256 local incorrecto. Se repetirán los bloques.")
                        # Keep a stable path for readers while publishing the verified ZIP.
                        os.link(staging,final)
                    self.after(0,self.write,f"ZIP local verificado y disponible en {final}")
                else:
                    jobs = [pool.submit(worker,i) for i in range(len(self.lanes))]
                for job in jobs:
                    job.result()
            if pipeline and (scratch/"data").exists() and (scratch/"data").samefile(final):
                (scratch/"data").unlink()
                for i in range(count):
                    (scratch/f"ok.{i}").unlink(missing_ok=True)
                scratch.rmdir()
            self.after(0,self.write,"Verificando SHA-256 en destino…")
            check(destination(f"""actual=$(sha256sum < {partial})
if [ "${{actual%% *}}" != "{digest}" ]; then
  rm -f {cache}/ok.*
  echo 'SHA-256 incorrecto. Se repetirán los bloques en el próximo intento.' >&2
  exit 1
fi
mv -fT -- {partial} {filename}
rm -f {cache}/ok.*
rmdir {cache}"""))
            self.after(0,self.write,"SHA-256 verificado · "+digest)
            self.after(0,self.write,"COMPLETADO")

        def execute():
            try:
                work()
            except Exception as exc:
                self.after(0,self.write,"ERROR: "+str(exc))
        threading.Thread(target=execute,daemon=True).start()


class BackupPanel(BackupOperations, ttk.Frame):
    def begin_meter(self, total):
        self.total = total
        self.started = time.monotonic()
        self.samples = deque([(self.started, 0, tuple(self.lanes))])
        self.tick()

    def tick(self):
        now = time.monotonic()
        sent = self.sent
        self.samples.append((now,sum(self.lanes),tuple(self.lanes)))
        while len(self.samples)>2 and self.samples[1][0] < now-8:
            self.samples.popleft()
        start, initial, prior = self.samples[0]
        interval = max(now-start,0.001)
        rate = (sum(self.lanes)-initial)/interval
        remaining = (self.total-sent)/rate if rate else None
        def duration(seconds):
            minutes, seconds = divmod(int(seconds),60)
            return f"{minutes//60:02}:{minutes%60:02}:{seconds:02}"
        eta = "Calculando…" if remaining is None else duration(remaining)
        if sent == self.total:
            eta = "Finalizando…"
        elif not rate and now-self.started >= 8:
            eta = "Sin avance"
        progress = self.wizard.progreso
        progress.actualizar(min(99.9,int(sent*1000/self.total)/10),
                            f"{sent/1e6:,.2f} de {self.total/1e6:,.2f} MB")
        self.stats.configure(text=f"{rate/1e6:.2f} MB/s     Restante  {eta}     Transcurrido  {duration(now-self.started)}")
        lanes = "   ".join(f"S{i+1}  {(v-prior[i])/interval/1e6:.2f}" for i,v in enumerate(self.lanes))
        self.stats.configure(text=self.stats["text"]+f"\nBloques {self.completed}/{self.count}    MB/s   "+lanes)
        if self.pipeline:
            self.stats.configure(text=f"Descarga local  {100*self.downloaded/self.total:.1f} %     Subida  {100*sent/self.total:.1f} %\n"+self.stats["text"])
        self.stats.grid()
        self.timer = self.after(500,self.tick)

    def __init__(self, parent, wizard):
        super().__init__(parent, style="Panel.TFrame", padding=(16, 4))
        self.wizard = wizard
        self.timer = None
        self.vars = {key: tk.StringVar(self) for key in FIELDS}
        self.vars.update(workers=tk.StringVar(self,"4"),block=tk.StringVar(self,"64"))
        for side in ("prod","qa"):
            self.vars[side+"_prefer"] = tk.StringVar(self,"0")
            self.vars[side+"_lan"] = tk.StringVar(self)
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, minsize=90)
        ttk.Label(self, text="Perfil de conexión", style="Field.TLabel").grid(row=0, sticky="w")
        self.keep_local = tk.BooleanVar(self,False)
        ttk.Checkbutton(self,text="Conservar ZIP en Downloads",variable=self.keep_local).grid(row=0,columnspan=2,sticky="e")
        self.profiles = Profiles(self,self.vars,CONFIG,locked=lambda:wizard.busy)
        self.profiles.grid(row=1,columnspan=2,sticky="ew")
        for row, key, title in ((2,"prod","Origen"), (7,"qa","Destino remoto")):
            ttk.Separator(self).grid(row=row, columnspan=2, sticky="ew", pady=5)
            ttk.Label(self, text=title, style="Section.TLabel").grid(row=row+1, columnspan=2, sticky="w")
            lan = ttk.Frame(self,style="Panel.TFrame")
            lan.grid(row=row+1,columnspan=2,sticky="e")
            ttk.Checkbutton(lan,text="Preferir LAN",variable=self.vars[key+"_prefer"]).pack(side="left")
            ttk.Button(lan,text="IP y puerto…",width=0,style="Lan.TButton",
                       command=lambda side=key:self.edit_lan(side)).pack(side="left",padx=(4,0))
            for offset, field, caption in ((2,"host","Servidor"),(3,"user","Usuario"),(4,"dir","Carpeta")):
                line = ttk.Frame(self, style="Panel.TFrame")
                line.grid(row=row+offset, columnspan=2, sticky="ew", pady=(2,0))
                ttk.Label(line, text=caption, width=9, style="Field.TLabel").pack(side="left")
                if field == "user":
                    ttk.Entry(line, width=6, textvariable=self.vars[key+"_port"]).pack(side="right")
                    ttk.Label(line, text="Puerto", style="Field.TLabel").pack(side="right", padx=8)
                ttk.Entry(line, width=1, textvariable=self.vars[key+"_"+field]).pack(fill="x", expand=True)
        ttk.Style(self).configure("Lan.TButton",padding=(4,1))
        self.actions = ttk.Frame(wizard, style="Panel.TFrame", padding=(22,12))
        self.actions.grid(row=3, column=0, sticky="ew")
        self.actions.grid_remove()
        for key,label,options in (("workers","Sesiones",("1","2","4","8")),("block","MiB por bloque",("16","32","64","128"))):
            if self.vars[key].get() not in options:
                self.vars[key].set(options[2])
            ttk.Label(self.actions,text=label,style="Hint.TLabel").pack(side="left",padx=5)
            ttk.Combobox(self.actions,state="readonly",width=4,values=options,textvariable=self.vars[key]).pack(side="left")
        ttk.Button(self.actions, text="Subir ZIP…", style="Primary.TButton", command=lambda:self.run("upload")).pack(side="right")
        ttk.Button(self.actions, text="Entre servidores", command=lambda:self.run("qa")).pack(side="right",padx=(0,6))
        ttk.Button(self.actions, text="Descargar",
                   command=lambda:self.run("download")).pack(side="right", padx=8)

    def edit_lan(self, side):
        var = self.vars[side+"_lan"]
        value = simpledialog.askstring("Conexión LAN","IPv4 privada y puerto SSH (IP:puerto)",
                                       initialvalue=var.get(),parent=self)
        if value is not None:
            var.set(value.strip())
            self.vars[side+"_prefer"].set("1" if value.strip() else "0")

    def run(self, mode):
        if self.wizard.busy:
            self.wizard._log("Hay una operación en curso.")
            return
        for side in (("prod","qa") if mode=="qa" else ("qa",) if mode=="upload" else ("prod",)):
            if self.vars[side+"_prefer"].get()=="1" and not self.vars[side+"_lan"].get():
                self.edit_lan(side)
                if not self.vars[side+"_lan"].get():
                    return
        super().run(mode)

    def write(self, message):
        w = self.wizard
        w._log(message)
        if message.startswith("Consultando"):
            self.sent = 0
            self.stats.grid_remove()
            w.busy = True
            w.progreso.set_estado("Buscando", "Último respaldo", "activo", 0)
        elif message.startswith("Encontrado"):
            w.progreso.set_estado("Transfiriendo", "Copia del ZIP en curso", "activo")
        elif message.startswith(("ERROR", "COMPLETADO")):
            if self.timer is not None:
                self.after_cancel(self.timer)
                self.timer = None
                elapsed = time.monotonic()-self.started
                self.stats.configure(text=f"{self.sent/1e6:,.2f} MB     Promedio  {sum(self.lanes)/1e6/max(elapsed,0.001):.2f} MB/s     Duración  {elapsed:.0f} s")
            w.busy = False
            ok = message == "COMPLETADO"
            w.progreso.set_estado("Completado" if ok else "Error", "Consulta la actividad",
                                  "correcto" if ok else "error", 100 if ok else 0)


class DeployWizard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SSH Tunnel Transfer")
        ancho = min(1180, self.winfo_screenwidth() - 64)
        alto = min(770, self.winfo_screenheight() - 84)
        self.geometry(f"{ancho}x{alto}")
        self.minsize(860, 600)
        self.configure(bg=COLORES["fondo"])
        self.events = queue.Queue()
        self.busy = False
        self.workspace = None
        self.ssh_config_path = None
        self.control_path = None
        self.tunnel_process = None
        self.tunnel_mappings = []
        self._build_ui()
        self.after(100, self._poll_events)
        self.protocol("WM_DELETE_WINDOW", self._close)


    def _build_ui(self):
        fuente_fija = configurar_estilos(self)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._build_header()

        cuerpo = ttk.Frame(self, padding=(22, 18))
        cuerpo.grid(row=1, column=0, sticky="nsew")
        cuerpo.rowconfigure(0, weight=1)
        cuerpo.columnconfigure(0, minsize=452)
        cuerpo.columnconfigure(1, weight=1)

        marco_config = ttk.Frame(cuerpo, style="Outline.TFrame", padding=1)
        marco_config.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        pestanas = ttk.Notebook(marco_config)
        pestanas.pack(fill="both", expand=True)
        self.form = DeploymentForm(pestanas)
        self.tunnel = TunnelPanel(pestanas, self._start_tunnel, self._stop_tunnel, self._open_tunnel_page)
        pestanas.add(self.form, text="Despliegue")
        pestanas.add(self.tunnel, text="Túnel SSH")
        self.tabs = pestanas
        fields = {k:getattr(self.form,k) for k in (
            "connection_mode","host","user","remote_dir","target_key",
            "agent_host","agent_port","agent_user","agent_key")}
        fields.update(tunnel_host=self.tunnel.host, tunnel_ports=self.tunnel.ports)
        self.profiles = Profiles(
            marco_config, fields, CONFIG.with_name("ssh-profiles.json"),
            self.form._mode_changed, lambda: self.busy or self.tunnel_process is not None)
        self.profiles.pack(before=pestanas,fill="x",pady=(0,4))
        self.backups = BackupPanel(pestanas, self)
        pestanas.add(self.backups, text="Transferir respaldos")
        ttk.Style(self).configure("TNotebook.Tab", padding=(9, 9))
        pestanas.enable_traversal()

        monitor = ttk.Frame(cuerpo)
        monitor.grid(row=0, column=1, sticky="nsew")
        self.progreso = DeploymentProgress(monitor)
        self.backups.stats = ttk.Label(self.progreso.detalle.master,style="Hint.TLabel",wraplength=270)
        self.progreso.bind("<Configure>", lambda e: self.backups.stats.configure(wraplength=max(200,e.width-40)))
        self.backups.stats.grid(row=3,column=0,columnspan=3,sticky="w",pady=(6,0))
        self.backups.stats.grid_remove()
        self.progreso.pack(fill="x", pady=(0, 14))
        self.actividad = ActivityPanel(monitor, fuente_fija)
        self.actividad.pack(fill="both", expand=True)

        for variable in (self.form.user, self.form.host):
            variable.trace_add("write", self._show_destination)
        self._show_destination()
        self._build_actions()
        pestanas.bind("<<NotebookTabChanged>>", self._change_tab)
        self.backups.vars["qa_host"].trace_add("write", self._show_destination)

    def _change_tab(self, event):
        active = self.tabs.select() == str(self.backups)
        if active:
            self.profiles.pack_forget()
        else:
            self.profiles.pack(before=self.tabs,fill="x",pady=(0,4))
        self.deploy_actions.grid_remove() if active else self.deploy_actions.grid()
        self.backups.actions.grid() if active else self.backups.actions.grid_remove()
        self._show_destination()

    def _build_header(self):
        c = COLORES
        encabezado = ttk.Frame(self, style="Header.TFrame", padding=(22, 16))
        encabezado.grid(row=0, column=0, sticky="ew")

        marca = tk.Canvas(encabezado, width=50, height=50, bg=c["acento"], highlightthickness=0)
        marca.pack(side="left", padx=(0, 14))
        marca.create_line(15, 29, 25, 19, 35, 29, width=3, fill=c["panel"], capstyle="round", joinstyle="round")
        marca.create_line(15, 20, 25, 10, 35, 20, width=3, fill=c["panel"], capstyle="round", joinstyle="round")
        marca.create_line(15, 38, 35, 38, width=3, fill=c["panel"], capstyle="round")

        titulo = ttk.Frame(encabezado, style="Header.TFrame")
        titulo.pack(side="left")
        ttk.Label(titulo, text="SSH TOOLKIT", style="HeaderHint.TLabel").pack(anchor="w")
        ttk.Label(titulo, text="Túnel y transferencia SSH", style="HeaderTitle.TLabel").pack(anchor="w")

        resumen = ttk.Frame(encabezado, style="Header.TFrame")
        resumen.pack(side="right")
        ttk.Label(resumen, text="Destino configurado", style="HeaderHint.TLabel").pack(anchor="e")
        self.destino_etiqueta = ttk.Label(resumen, style="HeaderTarget.TLabel", anchor="e", width=30)
        self.destino_etiqueta.pack(anchor="e", pady=(3, 0))

    def _show_destination(self, *_args):
        if self.backups is not None and self.tabs.select() == str(self.backups):
            self.destino_etiqueta.configure(text=self.backups.vars["qa_host"].get() or "Pendiente de configurar")
            return
        servidor = self.form.host.get().strip()
        usuario = self.form.user.get().strip()
        destino = f"{usuario}@{servidor}" if usuario and servidor else "Pendiente de configurar"
        self.destino_etiqueta.configure(text=destino)

    def _build_actions(self):
        ttk.Separator(self).grid(row=2, column=0, sticky="ew")
        acciones = ttk.Frame(self, style="Panel.TFrame", padding=(22, 12))
        self.deploy_actions = acciones
        acciones.grid(row=3, column=0, sticky="ew")
        ttk.Label(
            acciones, text="La vista previa no modifica la estación.", style="Hint.TLabel",
        ).pack(side="left", padx=(0, 12))

        botones = ttk.Frame(acciones, style="Panel.TFrame")
        botones.pack(side="right")
        self.test_button = ttk.Button(botones, text="Probar conexión", command=self._test_connection)
        self.test_button.pack(side="left")
        self.preview_button = ttk.Button(botones, text="Vista previa", command=self._preview)
        self.preview_button.pack(side="left", padx=8)
        self.deploy_button = ttk.Button(botones, text="Enviar versión", style="Primary.TButton", command=self._deploy)
        self.deploy_button.pack(side="left")

    def _log(self, texto, tono=None):
        self.actividad.escribir(texto, tono)


    def _validate(self):
        version = self.form.version.get()
        source = Path(self.form.source.get()).expanduser().resolve()
        if not source.is_dir() or not (source / "index.php").is_file() or not (source / "admin").is_dir():
            raise ValueError("La carpeta local no parece ser la raíz del proyecto (busco index.php y admin/).")
        host = self.form.host.get().strip()
        user = self.form.user.get().strip()
        remote_dir = self.form.remote_dir.get().strip().rstrip("/")
        if not re.fullmatch(r"[A-Za-z0-9.-]+", host):
            raise ValueError("Escribe una IP o nombre de servidor válido.")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", user):
            raise ValueError("El usuario SSH no tiene un formato válido.")
        if not re.fullmatch(r"/[A-Za-z0-9._/-]+", remote_dir) or remote_dir == "/" or "/../" in remote_dir + "/":
            raise ValueError("Usa una ruta remota completa, como /var/www/html, sin '..'.")
        if self.form.connection_mode.get() == "agent":
            agent_host = self.form.agent_host.get().strip()
            agent_user = self.form.agent_user.get().strip()
            try:
                port = int(self.form.agent_port.get())
            except ValueError:
                raise ValueError("El puerto del agente debe ser un número.")
            if not re.fullmatch(r"[A-Za-z0-9.-]+", agent_host) or not 1 <= port <= 65535:
                raise ValueError("Revisa el servidor o puerto del agente SSH.")
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", agent_user):
                raise ValueError("El usuario del agente no tiene un formato válido.")
        return {
            "version": version if version != "Otra carpeta" else "Personalizada",
            "source": source,
            "host": host,
            "user": user,
            "remote_dir": remote_dir,
        }

    def _parse_tunnel_mappings(self):
        remote_host = self.tunnel.host.get().strip()
        if not re.fullmatch(r"[A-Za-z0-9.-]+", remote_host):
            raise ValueError("El host de servicio debe ser una IP o un nombre válido.")
        mappings = []
        used_local = set()
        for item in self.tunnel.ports.get().split(","):
            item = item.strip()
            if not item:
                continue
            match = re.fullmatch(r"(\d{1,5}):(\d{1,5})", item)
            if not match:
                raise ValueError("Usa puertos con formato remoto:local, por ejemplo 80:18080,443:18443.")
            remote_port, local_port = map(int, match.groups())
            if not (1 <= remote_port <= 65535 and 1024 <= local_port <= 65535):
                raise ValueError("Los puertos remotos deben ir de 1 a 65535 y los locales de 1024 a 65535.")
            if local_port in used_local:
                raise ValueError("No repitas un puerto local en el mapeo.")
            used_local.add(local_port)
            mappings.append((remote_port, local_port))
        if not mappings:
            raise ValueError("Escribe al menos un mapeo, por ejemplo 80:18080.")
        return remote_host, mappings

    def _start_tunnel(self):
        if self.tunnel_process is not None and self.tunnel_process.poll() is None:
            mostrar_error(self, "Túnel activo", "El túnel SSH ya está funcionando.", "Información")
            return
        try:
            data = self._validate()
            remote_host, mappings = self._parse_tunnel_mappings()
            for _remote_port, local_port in mappings:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                    probe.bind(("127.0.0.1", local_port))
        except (ValueError, OSError) as error:
            mostrar_error(self, "Revisa los datos del túnel", str(error), "Datos del túnel")
            return

        config = self._ensure_ssh_config(data)
        command = [
            "ssh", "-F", config,
            "-o", "ExitOnForwardFailure=yes",
            "-o", "ControlMaster=no",
            "-o", "ControlPath=none",
            "-N",
        ]
        for remote_port, local_port in mappings:
            command.extend(["-L", "127.0.0.1:{0}:{1}:{2}".format(local_port, remote_host, remote_port)])
        command.append("deploy-target")
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=self._environment(),
            )
        except OSError as error:
            mostrar_error(self, "No se pudo iniciar el túnel", str(error), "Túnel SSH")
            return

        self.tunnel_process = process
        self.tunnel_mappings = mappings
        self.tunnel.set_estado("conectando")
        self._log("Iniciando túnel SSH hacia {0}@{1}…".format(data["user"], data["host"]))
        for remote_port, local_port in mappings:
            self._log("Puerto remoto {0}:{1} disponible localmente en 127.0.0.1:{2}.".format(remote_host, remote_port, local_port))

        def watch_process():
            for line in iter(process.stdout.readline, ""):
                self.events.put(("log", line.rstrip("\n")))
            code = process.wait()
            self.events.put(("tunnel_exit", process, code))

        threading.Thread(target=watch_process, daemon=True).start()
        self.after(700, lambda: self._confirm_tunnel_started(process))

    def _confirm_tunnel_started(self, process):
        if self.tunnel_process is not process or self.tunnel.estado != "conectando":
            return
        if process.poll() is not None:
            return
        self.tunnel.set_estado("activo")
        self._log("Túnel SSH activo.", "correcto")

    def _stop_tunnel(self):
        process = self.tunnel_process
        if process is None or process.poll() is not None:
            return
        self.tunnel.set_estado("deteniendo")
        process.terminate()

    def _open_tunnel_page(self):
        if self.tunnel_process is None or self.tunnel_process.poll() is not None:
            mostrar_error(self, "Túnel detenido", "Inicia el túnel primero.", "Información")
            return
        mapping_by_remote = dict(self.tunnel_mappings)
        if 80 in mapping_by_remote:
            url = "http://127.0.0.1:{0}/".format(mapping_by_remote[80])
        elif 443 in mapping_by_remote:
            url = "https://127.0.0.1:{0}/".format(mapping_by_remote[443])
        else:
            mostrar_error(self, "Puerto web no configurado", "Agrega 80:18080 o 443:18443 a los mapeos para abrir la página.", "Información")
            return
        webbrowser.open(url)
        self._log("Abriendo " + url)

    def _ensure_ssh_config(self, data):
        if not self.workspace:
            self.workspace = tempfile.mkdtemp(prefix="ssh-tunnel-transfer-")
            os.chmod(self.workspace, 0o700)
            self.ssh_config_path = os.path.join(self.workspace, "ssh_config")
            self.control_path = os.path.join(self.workspace, "%C")
        identity_line = lambda key: "  IdentityFile none" if not key else "  IdentityFile " + str(Path(key).expanduser().resolve())
        common = [
            "  IdentitiesOnly yes",
            "  IdentityAgent none",
            "  PreferredAuthentications publickey,password,keyboard-interactive",
            "  StrictHostKeyChecking accept-new",
            # Una prueba de conexión no debe dejar la interfaz bloqueada
            # durante minutos cuando el host o el salto no responden.
            "  ConnectTimeout 8",
            "  ConnectionAttempts 1",
            "  ServerAliveInterval 5",
            "  ServerAliveCountMax 1",
        ]
        # OpenSSH para Windows no maneja de forma fiable los sockets de
        # multiplexación (`ControlPath`) sobre rutas temporales de Windows.
        # ProxyJump sigue funcionando sin multiplexación.
        if sys.platform == "win32":
            common += ["  ControlMaster no"]
        else:
            common += [
                "  ControlMaster auto",
                "  ControlPersist 5m",
                "  ControlPath " + self.control_path,
            ]
        blocks = []
        if self.form.connection_mode.get() == "agent":
            blocks += [
                "Host deploy-jump",
                "  HostName " + self.form.agent_host.get().strip(),
                "  User " + self.form.agent_user.get().strip(),
                "  Port " + self.form.agent_port.get().strip(),
                identity_line(self.form.agent_key.get().strip()),
                *common,
                "",
            ]
        blocks += [
            "Host deploy-target",
            "  HostName " + data["host"],
            "  User " + data["user"],
            identity_line(self.form.target_key.get().strip()),
            *common,
        ]
        if self.form.connection_mode.get() == "agent":
            blocks.append("  ProxyJump deploy-jump")
        Path(self.ssh_config_path).write_text("\n".join(blocks) + "\n", encoding="utf-8")
        os.chmod(self.ssh_config_path, 0o600)
        return self.ssh_config_path

    def _environment(self):
        env = os.environ.copy()
        env["SSH_ASKPASS"] = str(Path(__file__).resolve())
        env["SSH_ASKPASS_REQUIRE"] = "force"
        env[ASKPASS_ENV] = "1"
        # OpenSSH en Linux no invoca askpass si DISPLAY no está definido,
        # aunque SSH_ASKPASS_REQUIRE=force esté activo.
        if sys.platform != "win32" and not env.get("DISPLAY"):
            env["DISPLAY"] = ":0"
        return env

    def _execute(self, cmd, env, on_line=None):
        process = subprocess.Popen(
            cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, bufsize=1, env=env,
        )
        output = []
        for line in iter(process.stdout.readline, ""):
            output.append(line)
            if on_line:
                on_line(line.rstrip("\n"))
        code = process.wait()
        if code:
            details = "".join(output).strip()
            raise RuntimeError(details or "El comando terminó con código " + str(code))
        return "".join(output)

    def _start_worker(self, title, work):
        if self.busy:
            return
        try:
            data = self._validate()
        except ValueError as error:
            mostrar_error(self, "Revisa los datos", str(error), "Datos incompletos")
            return
        self.busy = True
        self.progreso.set_estado(title, "Iniciando…", "activo", 0)
        for button in (self.test_button, self.preview_button, self.deploy_button):
            button.state(["disabled"])

        def log_from_worker(line):
            self.events.put(("log", line))

        last_progress = {"value": -1, "text": "", "time": 0.0}

        def report_progress(percent, text):
            now = time.monotonic()
            value = None if percent is None else max(0, min(100, int(percent)))
            if value == last_progress["value"] and text == last_progress["text"] and now - last_progress["time"] < 0.2:
                return
            last_progress.update(value=value, text=text, time=now)
            self.events.put(("progress", value, text))

        def ask_confirmation(text):
            waiting = threading.Event()
            result = {"value": False}
            self.events.put(("confirm", text, waiting, result))
            waiting.wait()
            return result["value"]

        def ask_secret(prompt):
            waiting = threading.Event()
            result = {"value": None}
            self.events.put(("secret", prompt, waiting, result))
            waiting.wait()
            if result["value"] is None:
                raise RuntimeError("Conexión cancelada: no se proporcionó la contraseña.")
            return result["value"]

        def worker():
            try:
                config = self._ensure_ssh_config(data)
                work(data, config, log_from_worker, ask_confirmation, ask_secret, report_progress)
                self.events.put(("done", title))
            except Exception as error:
                self.events.put(("error", str(error)))

        threading.Thread(target=worker, daemon=True).start()

    def _ssh(self, config, remote_command, env, logger):
        return self._execute(["ssh", "-F", config, "deploy-target", remote_command], env, logger)

    def _connect_sftp(self, data, ask_secret, logger):
        try:
            import paramiko
        except ImportError as error:
            raise RuntimeError("Falta Paramiko en esta computadora. Instálalo localmente con: python3 -m pip install paramiko") from error

        clients = []

        def connect(host, user, port, key_path, label, sock=None):
            client = paramiko.SSHClient()
            client.load_system_host_keys()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            key_file = str(Path(key_path).expanduser().resolve()) if key_path else None
            if key_file and not os.path.isfile(key_file):
                raise RuntimeError("No existe el archivo de llave indicado para " + label + ".")
            password = ask_secret("Contraseña SSH o frase de la llave para {0}@{1}".format(user, host))
            client.connect(
                hostname=host,
                port=port,
                username=user,
                password=password or None,
                key_filename=key_file,
                allow_agent=False,
                look_for_keys=False,
                sock=sock,
                timeout=15,
                banner_timeout=15,
                auth_timeout=15,
            )
            clients.append(client)
            logger("Conexión SFTP lista: " + label + ".")
            return client

        try:
            jump = None
            if self.form.connection_mode.get() == "agent":
                jump = connect(
                    self.form.agent_host.get().strip(),
                    self.form.agent_user.get().strip(),
                    int(self.form.agent_port.get()),
                    self.form.agent_key.get().strip(),
                    "agente SSH",
                )
            sock = None
            if jump is not None:
                transport = jump.get_transport()
                if transport is None or not transport.is_active():
                    raise RuntimeError("La conexión con el agente SSH se cerró.")
                sock = transport.open_channel("direct-tcpip", (data["host"], 22), ("127.0.0.1", 0))
            target = connect(data["host"], data["user"], 22, self.form.target_key.get().strip(), "servidor destino", sock=sock)
            return target.open_sftp(), clients
        except Exception:
            for client in reversed(clients):
                client.close()
            raise

    @staticmethod
    def _excluded_path(relative):
        parts = relative.parts
        if any(part in {".git", ".github", "storage", "tests", "docs", "tools", ".vscode", ".idea"} for part in parts):
            return True
        name = relative.name
        if name == ".env" or name.startswith(".env."):
            return True
        if name in {".gitignore", ".gitattributes", ".DS_Store"}:
            return True
        if len(parts) == 1 and name in {"README.md", "AGENTS.md"}:
            return True
        return False

    @staticmethod
    def _sftp_lstat(sftp, remote_path):
        try:
            return sftp.lstat(remote_path)
        except OSError as error:
            if getattr(error, "errno", None) == 2:
                return None
            raise

    @staticmethod
    def _paramiko_command(client, command, logger):
        _stdin, stdout, stderr = client.exec_command(command, timeout=60)
        out = stdout.read().decode("utf-8", errors="replace")
        err = stderr.read().decode("utf-8", errors="replace")
        status = stdout.channel.recv_exit_status()
        combined = out + err
        for line in combined.splitlines():
            logger(line)
        if status:
            raise RuntimeError(combined.strip() or "El comando remoto terminó con código " + str(status))
        return combined

    def _local_entry_count(self, source):
        total = 0
        for current, dirnames, filenames in os.walk(source, topdown=True, followlinks=False):
            current_path = Path(current)
            included_dirs = []
            for dirname in dirnames:
                local_dir = current_path / dirname
                if not self._excluded_path(local_dir.relative_to(source)):
                    total += 1
                    if not local_dir.is_symlink():
                        included_dirs.append(dirname)
            dirnames[:] = included_dirs
            total += sum(not self._excluded_path((current_path / filename).relative_to(source)) for filename in filenames)
        return max(total, 1)

    def _compare_sftp_files(self, sftp, source, remote_dir, logger, upload, progress=None):
        source = Path(source)
        remote_dir = remote_dir.rstrip("/")
        remote_root_info = sftp.stat(remote_dir)
        if not stat.S_ISDIR(remote_root_info.st_mode):
            raise RuntimeError("La ruta remota no es una carpeta: " + remote_dir)
        upload_files = []
        metadata_files = []
        directory_metadata = []
        local_symlinks = []
        missing_remote_dirs = set()
        unchanged = 0
        total_scan = self._local_entry_count(source)
        scanned = 0
        scan_start = 45 if upload else 0
        scan_span = 5 if upload else 90

        def scan_tick(relative):
            nonlocal scanned
            scanned += 1
            if progress and (scanned % 10 == 0 or scanned >= total_scan):
                percent = scan_start + scan_span * min(scanned, total_scan) / total_scan
                progress(percent, "Comparando {0}/{1}: {2}".format(min(scanned, total_scan), total_scan, relative))

        if progress:
            progress(scan_start, "Comparando archivos de la estación…")

        def parent_is_missing(remote_path):
            parent = posixpath.dirname(remote_path)
            while parent and parent != remote_dir:
                if parent in missing_remote_dirs:
                    return True
                next_parent = posixpath.dirname(parent)
                if next_parent == parent:
                    break
                parent = next_parent
            return False

        for current, dirnames, filenames in os.walk(source, topdown=True, followlinks=False):
            current_path = Path(current)
            rel_current = current_path.relative_to(source)
            remote_current = remote_dir if str(rel_current) == "." else posixpath.join(remote_dir, rel_current.as_posix())
            if str(rel_current) != ".":
                current_info = current_path.stat()
                remote_info = None if parent_is_missing(remote_current) else self._sftp_lstat(sftp, remote_current)
                if remote_info is None:
                    missing_remote_dirs.add(remote_current)
                    if upload:
                        sftp.mkdir(remote_current, stat.S_IMODE(current_info.st_mode))
                    directory_metadata.append((remote_current, current_info))
                elif not stat.S_ISDIR(remote_info.st_mode):
                    raise RuntimeError("En el servidor hay un archivo donde debería existir la carpeta " + rel_current.as_posix())
                elif stat.S_IMODE(remote_info.st_mode) != stat.S_IMODE(current_info.st_mode) or int(remote_info.st_mtime) != int(current_info.st_mtime):
                    directory_metadata.append((remote_current, current_info))

            included_dirs = []
            for dirname in list(dirnames):
                local_dir = current_path / dirname
                if self._excluded_path(local_dir.relative_to(source)):
                    continue
                scan_tick(local_dir.relative_to(source).as_posix())
                if local_dir.is_symlink():
                    local_symlinks.append(local_dir)
                    continue
                included_dirs.append(dirname)
            dirnames[:] = included_dirs

            for filename in filenames:
                local_path = current_path / filename
                relative = local_path.relative_to(source)
                if self._excluded_path(relative):
                    continue
                scan_tick(relative.as_posix())
                if local_path.is_symlink():
                    local_symlinks.append(local_path)
                    continue
                local_info = local_path.stat()
                remote_path = posixpath.join(remote_dir, relative.as_posix())
                remote_info = None if parent_is_missing(remote_path) else self._sftp_lstat(sftp, remote_path)
                if remote_info is not None and stat.S_ISLNK(remote_info.st_mode):
                    if upload:
                        sftp.remove(remote_path)
                    remote_info = None
                if remote_info is not None and not stat.S_ISREG(remote_info.st_mode):
                    raise RuntimeError("En el servidor hay una carpeta u otro elemento donde debería estar " + relative.as_posix())
                if remote_info is None or remote_info.st_size != local_info.st_size or int(remote_info.st_mtime) != int(local_info.st_mtime):
                    upload_files.append((local_path, remote_path, local_info))
                elif stat.S_IMODE(remote_info.st_mode) != stat.S_IMODE(local_info.st_mode):
                    metadata_files.append((remote_path, local_info))
                else:
                    unchanged += 1

        new_symlinks = []
        for local_path in local_symlinks:
            relative = local_path.relative_to(source)
            remote_path = posixpath.join(remote_dir, relative.as_posix())
            target = os.readlink(local_path)
            remote_info = None if parent_is_missing(remote_path) else self._sftp_lstat(sftp, remote_path)
            if remote_info is not None and stat.S_ISLNK(remote_info.st_mode) and sftp.readlink(remote_path) == target:
                unchanged += 1
                continue
            if remote_info is not None:
                if stat.S_ISDIR(remote_info.st_mode):
                    raise RuntimeError("No se reemplazó la carpeta remota " + relative.as_posix() + " por un enlace simbólico.")
                if upload:
                    sftp.remove(remote_path)
            new_symlinks.append((local_path, remote_path, target))

        changed_count = len(upload_files) + len(metadata_files) + len(new_symlinks) + len(directory_metadata)
        logger("Comparación SFTP: {0} elemento(s) nuevo(s) o modificado(s), {1} archivos sin cambios.".format(changed_count, unchanged))
        if not upload:
            for local_path, _remote_path, _info in upload_files[:30]:
                logger("Enviar: " + local_path.relative_to(source).as_posix())
            if len(upload_files) > 30:
                logger("… y {0} archivos más.".format(len(upload_files) - 30))
            if progress:
                progress(100, "Comparación lista: {0} elemento(s) por enviar.".format(changed_count))
            return changed_count, unchanged

        total_weight = sum(max(local_info.st_size, 1) for _local_path, _remote_path, local_info in upload_files)
        total_weight += len(metadata_files) + len(new_symlinks) + len(directory_metadata)
        sent_weight = 0
        upload_start = scan_start + scan_span
        upload_span = 100 - upload_start
        for index, (local_path, remote_path, local_info) in enumerate(upload_files, start=1):
            logger("Enviando: " + local_path.relative_to(source).as_posix())
            file_weight = max(local_info.st_size, 1)

            def transfer_tick(transferred, total, label=local_path.relative_to(source).as_posix(), item=index):
                if progress:
                    portion = min(transferred, total) / max(total, 1)
                    percent = upload_start + upload_span * (sent_weight + file_weight * portion) / max(total_weight, 1)
                    progress(percent, "Enviando archivo {0}/{1}: {2} ({3}%)".format(item, len(upload_files), label, int(portion * 100)))

            sftp.put(str(local_path), remote_path, callback=transfer_tick, confirm=True)
            sftp.chmod(remote_path, stat.S_IMODE(local_info.st_mode))
            sftp.utime(remote_path, (int(local_info.st_atime), int(local_info.st_mtime)))
            sent_weight += file_weight
            if progress:
                progress(upload_start + upload_span * sent_weight / max(total_weight, 1), "Archivo {0}/{1} enviado.".format(index, len(upload_files)))
        for remote_path, local_info in metadata_files:
            sftp.chmod(remote_path, stat.S_IMODE(local_info.st_mode))
            sftp.utime(remote_path, (int(local_info.st_atime), int(local_info.st_mtime)))
            sent_weight += 1
            if progress:
                progress(upload_start + upload_span * sent_weight / max(total_weight, 1), "Actualizando permisos y fecha…")
        for local_path, remote_path, target in new_symlinks:
            sftp.symlink(target, remote_path)
            logger("Enlace actualizado: " + local_path.relative_to(source).as_posix())
            sent_weight += 1
            if progress:
                progress(upload_start + upload_span * sent_weight / max(total_weight, 1), "Actualizando enlaces…")
        for remote_path, local_info in reversed(directory_metadata):
            sftp.chmod(remote_path, stat.S_IMODE(local_info.st_mode))
            sftp.utime(remote_path, (int(local_info.st_atime), int(local_info.st_mtime)))
            sent_weight += 1
            if progress:
                progress(upload_start + upload_span * sent_weight / max(total_weight, 1), "Actualizando carpetas…")
        if progress:
            progress(100, "Sincronización de archivos terminada.")
        return changed_count, unchanged

    def _test_connection(self):
        def work(data, _config, logger, _confirm, ask_secret, progress):
            progress(5, "Probando acceso SSH…")
            logger("Probando SSH a " + data["user"] + "@" + data["host"] + "…")
            cmd = "test -d {0} && test -f {0}/index.php && printf 'Carpeta remota lista\\n'".format(shlex.quote(data["remote_dir"]))
            sftp = None
            clients = []
            try:
                # Paramiko permite solicitar la contraseña en la ventana
                # principal; no dependemos de SSH_ASKPASS ni de un proceso
                # externo que pueda quedarse esperando en segundo plano.
                sftp, clients = self._connect_sftp(data, ask_secret, logger)
                _, stdout, stderr = clients[-1].exec_command(cmd)
                salida = stdout.read().decode("utf-8", "replace").strip()
                error = stderr.read().decode("utf-8", "replace").strip()
                if stdout.channel.recv_exit_status() != 0:
                    raise RuntimeError(error or salida or "La carpeta remota no está disponible.")
                logger(salida or "Carpeta remota lista.")
                progress(100, "Conexión y carpeta verificadas.")
            finally:
                if sftp is not None:
                    sftp.close()
                for client in reversed(clients):
                    client.close()
        self._start_worker("Prueba de conexión", work)

    def _preview(self):
        def work(data, _config, logger, _confirm, ask_secret, progress):
            logger("Comparando archivos por SFTP; no se copiará nada.")
            progress(0, "Conectando por SFTP…")
            sftp, clients = self._connect_sftp(data, ask_secret, logger)
            try:
                self._compare_sftp_files(sftp, data["source"], data["remote_dir"], logger, upload=False, progress=progress)
                logger("Vista previa terminada; no se modificaron archivos.")
            finally:
                sftp.close()
                for client in reversed(clients):
                    client.close()
        self._start_worker("Vista previa", work)

    def _rsync_project(self, data, config, logger, progress):
        if shutil.which("rsync") is None:
            raise RuntimeError("No se encontró rsync. Instálalo o desactiva la opción rsync.")
        target_key = self.form.target_key.get().strip()
        agent_key = self.form.agent_key.get().strip()
        if not target_key or (self.form.connection_mode.get() == "agent" and not agent_key):
            raise RuntimeError("rsync requiere una llave SSH para el destino y, si usas agente, otra para el salto.")
        source = str(Path(data["source"]).resolve()) + os.sep
        target = "deploy-target:" + data["remote_dir"].rstrip("/") + "/"
        command = ["rsync", "-az", "--human-readable", "--info=progress2", "-e", "ssh -F " + config, source, target]
        logger("Sincronizando con rsync…")
        progress(10, "Ejecutando rsync…")
        self._execute(command, self._environment(), logger)
        progress(100, "Sincronización rsync terminada.")

    def _deploy(self):
        try:
            data = self._validate()
        except ValueError as error:
            mostrar_error(self, "Revisa los datos", str(error), "Datos incompletos")
            return
        stamp = time.strftime("%Y%m%d-%H%M%S")
        backup = data["remote_dir"] + ".respaldo." + stamp
        create_backup = self.form.make_backup.get()
        migrations = self.form.run_migrations.get()
        use_rsync = self.form.use_rsync.get()
        connection = "Por agente SSH" if self.form.connection_mode.get() == "agent" else "Directa"
        resumen = (
            ("Versión", data["version"]),
            ("Origen", str(data["source"])),
            ("Destino", f"{data['user']}@{data['host']}:{data['remote_dir']}"),
            ("Conexión", connection),
            ("Respaldo si hay cambios", backup if create_backup else "Desactivado"),
            ("Migraciones", "Revisar después de copiar" if migrations else "Omitir revisión"),
            ("Método", "rsync" if use_rsync else "SFTP"),
        )
        if not DeploymentConfirmation(self, resumen).result:
            return

        def work(current, config, logger, confirm, ask_secret, progress):
            remote = current["remote_dir"]
            if use_rsync:
                motivo = None
                if migrations:
                    motivo = "rsync no se puede combinar con la revisión automática de migraciones."
                elif shutil.which("rsync") is None:
                    motivo = "rsync no está instalado o no se encuentra en PATH."
                elif not self.form.target_key.get().strip() or (self.form.connection_mode.get() == "agent" and not self.form.agent_key.get().strip()):
                    motivo = "rsync requiere una llave SSH para el destino y, si usas agente, otra para el salto."
                if motivo:
                    pregunta = motivo + "\n\n¿Continuar con la comparación y transferencia SFTP normal?"
                    if not confirm(pregunta):
                        raise RuntimeError(motivo)
                    logger(motivo + " Se continuará con SFTP.")
                else:
                    try:
                        self._rsync_project(current, config, logger, progress)
                        return
                    except Exception as error:
                        pregunta = "rsync no pudo completar la transferencia.\n\nDetalle: {0}\n\n¿Continuar con SFTP normal?".format(error)
                        if not confirm(pregunta):
                            raise
                        logger("rsync falló; se continuará con SFTP.")
            logger("Comparando archivos del proyecto contra la estación por SFTP…")
            progress(0, "Conectando por SFTP…")
            sftp, clients = self._connect_sftp(current, ask_secret, logger)
            try:
                changed, unchanged = self._compare_sftp_files(
                    sftp,
                    current["source"],
                    remote,
                    logger,
                    upload=False,
                    progress=lambda percent, detail: progress(percent * 0.4, detail),
                )
                if changed == 0:
                    logger("La estación ya tiene todos los archivos actuales. No se creó respaldo ni se copió nada.")
                    return
                if create_backup:
                    logger("Creando respaldo remoto: " + backup)
                    progress(45, "Creando respaldo en el servidor…")
                    self._paramiko_command(clients[-1], "cp -a -- {0} {1}".format(shlex.quote(remote), shlex.quote(backup)), logger)
                logger("Subiendo solo los archivos nuevos o modificados…")

                def progreso_archivos(porcentaje, detalle):
                    progress(min(porcentaje, 95) if migrations else porcentaje, detalle)

                self._compare_sftp_files(sftp, current["source"], remote, logger, upload=True, progress=progreso_archivos)
                logger("Sincronización terminada. Archivos sin cambios: {0}.".format(unchanged))
                if migrations:
                    progress(96, "Comprobando migraciones…")
                    migration_script = shlex.quote(remote + "/bin/db")
                    exists = self._paramiko_command(
                        clients[-1],
                        "if test -f {0}; then printf 'MIGRATIONS_AVAILABLE\\n'; else printf 'MIGRATIONS_MISSING\\n'; fi".format(migration_script),
                        logger,
                    )
                    if "MIGRATIONS_MISSING" in exists:
                        logger("No existe bin/db en el servidor; se omite la revisión de migraciones.")
                    else:
                        logger("Revisando migraciones pendientes…")
                        status_cmd = "cd {0} && php bin/db status".format(shlex.quote(remote))
                        status_output = self._paramiko_command(clients[-1], status_cmd, logger)
                        progress(97, "Esperando confirmación de migraciones…")
                        if confirm("Estado de migraciones:\n\n" + status_output + "\n\n¿Ejecutar las pendientes ahora?"):
                            progress(98, "Ejecutando migraciones…")
                            logger("Ejecutando migraciones…")
                            self._paramiko_command(clients[-1], "cd {0} && php bin/db migrate".format(shlex.quote(remote)), logger)
                            logger("Migraciones terminadas.")
                        else:
                            logger("No se ejecutaron migraciones.")
            finally:
                sftp.close()
                for client in reversed(clients):
                    client.close()
            if create_backup:
                logger("Respaldo anterior: " + backup)

        self._start_worker("Envío", work)

    @staticmethod
    def _error_amigable(mensaje):
        """Convierte fallos de red SSH en diagnósticos accionables."""
        texto = str(mensaje)
        normalizado = texto.lower()
        alcance = (
            "timed out" in normalizado
            or "connection timed out" in normalizado
            or "no route to host" in normalizado
            or "network is unreachable" in normalizado
            or "could not resolve hostname" in normalizado
            or "connection refused" in normalizado
        )
        autenticacion = (
            "too many authentication failures" in normalizado
            or "permission denied" in normalizado
            or "authentication failed" in normalizado
        )
        if alcance:
            return (
                "Falla de alcance: no se pudo contactar la estación o el agente por SSH.\n\n"
                "Revisa la IP de destino, el puerto SSH (normalmente 22), la ruta de red y el firewall.\n\n"
                "Detalle técnico: " + texto
            )
        if autenticacion:
            return (
                "Falla de autenticación SSH: el agente rechazó las credenciales o se enviaron demasiadas llaves.\n\n"
                "Selecciona una sola llave válida y verifica el usuario del agente y del destino.\n\n"
                "Detalle técnico: " + texto
            )
        return texto

    def _poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "log":
                    self._log(event[1])
                elif event[0] == "progress":
                    self.progreso.actualizar(event[1], event[2])
                elif event[0] == "confirm":
                    accepted = messagebox.askyesno("Migraciones de base de datos", event[1], parent=self)
                    event[3]["value"] = accepted
                    event[2].set()
                elif event[0] == "secret":
                    answer = pedir_secreto_en_ventana(self, event[1])
                    event[3]["value"] = answer
                    event[2].set()
                elif event[0] == "tunnel_exit":
                    process, code = event[1], event[2]
                    if self.tunnel_process is process:
                        self.tunnel_process = None
                        if code == 0 or self.tunnel.estado == "deteniendo":
                            self.tunnel.set_estado("detenido")
                            self._log("Túnel SSH detenido.")
                        else:
                            self.tunnel.set_estado("error")
                            self._log("El proceso del túnel terminó con código {0}.".format(code), "error")
                elif event[0] in ("done", "error"):
                    self.busy = False
                    for button in (self.test_button, self.preview_button, self.deploy_button):
                        button.state(["!disabled"])
                    if event[0] == "done":
                        mensaje = f"Se completó la operación «{event[1]}»."
                        self.progreso.set_estado("Completado", event[1], "correcto", 100)
                        self._log(mensaje, "correcto")
                        mostrar_error(self, "Completado", mensaje, "Operación completada")
                    else:
                        diagnostico = self._error_amigable(event[1])
                        self.progreso.set_estado("Interrumpido", "Revisa el registro de actividad.", "error")
                        self._log("Error: " + diagnostico, "error")
                        if diagnostico.startswith("Falla de alcance"):
                            categoria = "Falla de alcance"
                        elif diagnostico.startswith("Falla de autenticación"):
                            categoria = "Falla de autenticación"
                        else:
                            categoria = "No se completó"
                        mostrar_error(self, "Diagnóstico de conexión", diagnostico, categoria)
        except queue.Empty:
            pass
        self.after(100, self._poll_events)

    def _close(self):
        tunnel_running = self.tunnel_process is not None and self.tunnel_process.poll() is None
        if self.busy or tunnel_running:
            if not messagebox.askyesno("Trabajo en curso", "¿Cerrar la ventana? La operación activa podría detenerse.", parent=self):
                return
        if tunnel_running:
            self.tunnel_process.terminate()
            try:
                self.tunnel_process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.tunnel_process.kill()
        if self.workspace and self.ssh_config_path:
            for alias in ("deploy-target", "deploy-jump"):
                try:
                    subprocess.run(["ssh", "-F", self.ssh_config_path, "-O", "exit", alias],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=2, check=False)
                except Exception:
                    pass
            shutil.rmtree(self.workspace, ignore_errors=True)
        self.destroy()


if __name__ == "__main__":
    if os.environ.get(ASKPASS_ENV) == "1":
        raise SystemExit(askpass_main())
    DeployWizard().mainloop()

from __future__ import annotations

import os
import queue
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Callable

from . import autostart, paths
from .config import BUTTONS, BUTTON_LABELS, Mapping
from .hotkeys import (
    capture_to_keys,
    format_hotkey,
    format_modifiers,
    keysym_to_token,
    modifier_from_keysym,
)
from .service import AppService

STATUS_COLOR = "#4b5563"
ERROR_COLOR = "#b91c1c"
MUTED_COLOR = "#6b7280"


class AppWindow:
    def __init__(
        self,
        root: tk.Tk,
        service: AppService,
        on_quit: Callable[[], None],
        tray_available: bool = False,
        hook_error: str | None = None,
    ) -> None:
        self.root = root
        self.service = service
        self._on_quit = on_quit
        self._tray_available = tray_available
        self._hook_error = hook_error
        self._hide_notice_shown = False
        self._status_after: str | None = None
        self._build_window()
        self._build_ui()
        self.refresh()
        self._load_autostart()
        self._restore_status()
        self._place_window()
        self.root.protocol("WM_DELETE_WINDOW", self.hide)

    def set_tray_available(self, available: bool) -> None:
        self._tray_available = available

    def show(self) -> None:
        self.root.deiconify()
        if self.root.state() == "iconic":
            self.root.state("normal")
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(120, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()

    def hide(self) -> None:
        if not self._tray_available and not self._hide_notice_shown:
            messagebox.showinfo(
                "Seguir en segundo plano",
                (
                    "La ventana se ocultará, pero las asignaciones seguirán "
                    "funcionando en segundo plano.\n\n"
                    "Vuelve a abrir la aplicación para mostrar esta ventana.\n"
                    "Usa «Salir completamente» para detenerla."
                ),
                parent=self.root,
            )
            self._hide_notice_shown = True
        self.root.withdraw()

    def quit_app(self) -> None:
        confirmed = messagebox.askyesno(
            "Salir de la aplicación",
            (
                "¿Detener la aplicación?\n\n"
                "Los botones dejarán de ejecutar sus combinaciones hasta que "
                "vuelvas a abrirla."
            ),
            parent=self.root,
        )
        if confirmed:
            self._on_quit()

    def _build_window(self) -> None:
        self.root.title(paths.APP_DISPLAY_NAME)
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)
        style = ttk.Style(self.root)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure(
            "Title.TLabel",
            font=("Segoe UI Semibold", 20),
        )
        style.configure(
            "Subtitle.TLabel",
            foreground=STATUS_COLOR,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview",
            rowheight=30,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            font=("Segoe UI Semibold", 10),
        )
        try:
            icon = paths.icon_path()
            if icon.exists():
                self.root.iconbitmap(default=str(icon))
        except tk.TclError:
            pass

    def _place_window(self) -> None:
        self.root.update_idletasks()
        required_width = self.root.winfo_reqwidth()
        required_height = self.root.winfo_reqheight()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = min(max(800, required_width), max(screen_width - 80, 640))
        height = min(max(720, required_height), max(screen_height - 80, 600))
        minimum_width = min(max(640, required_width), screen_width - 80)
        minimum_height = min(max(620, required_height), screen_height - 80)
        self.root.minsize(minimum_width, minimum_height)
        x = max((screen_width - width) // 2, 0)
        y = max((screen_height - height) // 2, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=(24, 20, 24, 16))
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)

        header = ttk.Frame(main)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(
            header,
            text=paths.APP_DISPLAY_NAME,
            style="Title.TLabel",
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text=(
                "Guarda perfiles con distintas combinaciones para Word, "
                "juegos o cualquier otra tarea."
            ),
            style="Subtitle.TLabel",
            wraplength=700,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        profile_frame = ttk.LabelFrame(
            main,
            text="Perfil",
            padding=(14, 10, 14, 12),
        )
        profile_frame.grid(row=1, column=0, sticky="ew", pady=(18, 0))
        profile_frame.columnconfigure(1, weight=1)

        ttk.Label(profile_frame, text="Perfil activo").grid(
            row=0,
            column=0,
            sticky="w",
        )
        self.profile_var = tk.StringVar()
        self.profile_combo = ttk.Combobox(
            profile_frame,
            textvariable=self.profile_var,
            state="readonly",
            width=28,
        )
        self.profile_combo.grid(
            row=0,
            column=1,
            sticky="w",
            padx=(10, 12),
        )
        self.profile_combo.bind(
            "<<ComboboxSelected>>",
            self._on_profile_selected,
        )

        profile_buttons = ttk.Frame(profile_frame)
        profile_buttons.grid(row=0, column=2, sticky="e")
        ttk.Button(
            profile_buttons,
            text="Nuevo",
            command=self.create_profile,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            profile_buttons,
            text="Duplicar",
            command=self.duplicate_profile,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            profile_buttons,
            text="Renombrar",
            command=self.rename_profile,
        ).pack(side="left", padx=(0, 6))
        self.profile_delete_button = ttk.Button(
            profile_buttons,
            text="Eliminar",
            command=self.delete_profile,
        )
        self.profile_delete_button.pack(side="left")

        mappings_frame = ttk.LabelFrame(
            main,
            text="Asignaciones",
            padding=(14, 10, 14, 14),
        )
        mappings_frame.grid(row=2, column=0, sticky="nsew", pady=(12, 0))
        mappings_frame.columnconfigure(0, weight=1)
        mappings_frame.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            mappings_frame,
            columns=("button", "action", "state"),
            show="headings",
            selectmode="browse",
            height=6,
        )
        self.tree.heading("button", text="Botón del mouse")
        self.tree.heading("action", text="Acción")
        self.tree.heading("state", text="Estado")
        self.tree.column("button", width=220, minwidth=180, anchor="w")
        self.tree.column("action", width=340, minwidth=220, anchor="w")
        self.tree.column("state", width=110, minwidth=90, anchor="center")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.tag_configure("disabled", foreground="#9ca3af")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Double-1>", self._on_tree_double_click)

        scrollbar = ttk.Scrollbar(
            mappings_frame,
            orient="vertical",
            command=self.tree.yview,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.empty_label = ttk.Label(
            mappings_frame,
            text=(
                "Todavía no hay asignaciones. Pulsa «Agregar» para crear "
                "la primera."
            ),
            foreground=MUTED_COLOR,
        )
        self.empty_label.grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(10, 0),
        )

        action_bar = ttk.Frame(mappings_frame)
        action_bar.grid(
            row=2,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(14, 0),
        )
        action_bar.columnconfigure(0, weight=1)
        add_button = ttk.Button(
            action_bar,
            text="Agregar",
            command=self.add_mapping,
        )
        add_button.grid(row=0, column=0, sticky="w")
        self.toggle_button = ttk.Button(
            action_bar,
            text="Activar / Desactivar",
            command=self.toggle_mapping,
            state="disabled",
        )
        self.toggle_button.grid(row=0, column=1, padx=(8, 8))
        self.edit_button = ttk.Button(
            action_bar,
            text="Editar",
            command=self.edit_mapping,
            state="disabled",
        )
        self.edit_button.grid(row=0, column=2, padx=(0, 8))
        self.delete_button = ttk.Button(
            action_bar,
            text="Eliminar",
            command=self.delete_mapping,
            state="disabled",
        )
        self.delete_button.grid(row=0, column=3)

        options_frame = ttk.LabelFrame(
            main,
            text="Opciones del perfil",
            padding=(14, 10, 14, 14),
        )
        options_frame.grid(row=3, column=0, sticky="ew", pady=(16, 0))
        options_frame.columnconfigure(0, weight=1)

        self.suppress_var = tk.BooleanVar()
        self.suppress_check = ttk.Checkbutton(
            options_frame,
            text="Reemplazar la función original del botón (recomendado)",
            variable=self.suppress_var,
            command=self._toggle_suppress,
        )
        self.suppress_check.grid(row=0, column=0, sticky="w")
        ttk.Label(
            options_frame,
            text=(
                "Al desactivarlo, se ejecutará la acción original del botón "
                "y además la combinación asignada."
            ),
            foreground=MUTED_COLOR,
            wraplength=690,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(2, 10))

        autostart_row = ttk.Frame(options_frame)
        autostart_row.grid(row=2, column=0, sticky="ew")
        autostart_row.columnconfigure(0, weight=1)
        self.autostart_var = tk.BooleanVar(value=False)
        self.autostart_check = ttk.Checkbutton(
            autostart_row,
            text="Iniciar automáticamente con Windows",
            variable=self.autostart_var,
            command=self._toggle_autostart,
        )
        self.autostart_check.grid(row=0, column=0, sticky="w")
        ttk.Button(
            autostart_row,
            text="Abrir carpeta de configuración",
            command=self._open_config_folder,
        ).grid(row=0, column=1, sticky="e")

        footer = ttk.Frame(main)
        footer.grid(row=4, column=0, sticky="ew", pady=(16, 0))
        footer.columnconfigure(0, weight=1)
        self.status_var = tk.StringVar()
        self.status_label = ttk.Label(
            footer,
            textvariable=self.status_var,
            foreground=STATUS_COLOR,
            wraplength=500,
            justify="left",
        )
        self.status_label.grid(row=0, column=0, sticky="w")
        ttk.Button(
            footer,
            text="Ocultar",
            command=self.hide,
        ).grid(row=0, column=1, padx=(8, 8))
        ttk.Button(
            footer,
            text="Salir completamente",
            command=self.quit_app,
        ).grid(row=0, column=2)

    def refresh(self) -> None:
        config = self.service.snapshot()
        names = config.profile_names()
        self.profile_combo.configure(values=names)
        self.profile_var.set(config.active_profile)
        self.profile_delete_button.configure(
            state="normal" if len(names) > 1 else "disabled"
        )
        selected = self._selected_button()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for mapping in config.sorted_mappings():
            state_text = "Activa" if mapping.enabled else "Desactivada"
            tags = () if mapping.enabled else ("disabled",)
            self.tree.insert(
                "",
                "end",
                iid=mapping.button,
                values=(
                    BUTTON_LABELS[mapping.button],
                    format_hotkey(mapping.keys),
                    state_text,
                ),
                tags=tags,
            )
        if selected and self.tree.exists(selected):
            self.tree.selection_set(selected)
        self.suppress_var.set(config.suppress_original)
        if config.mappings:
            self.empty_label.grid_remove()
        else:
            self.empty_label.grid()
        self._update_selection_buttons()

    def _on_profile_selected(self, _event=None) -> None:
        name = self.profile_var.get()
        try:
            changed = self.service.set_active_profile(name)
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            self.refresh()
            return
        if changed:
            self.refresh()
            self._flash_status(f"Perfil «{name}» activado.")

    def create_profile(self) -> None:
        name = simpledialog.askstring(
            "Nuevo perfil",
            "Nombre del perfil:",
            initialvalue=self._unique_profile_name("Nuevo perfil"),
            parent=self.root,
        )
        if name is None:
            return
        try:
            created = self.service.create_profile(name)
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            return
        self.refresh()
        self._flash_status(f"Perfil «{created}» creado.")

    def duplicate_profile(self) -> None:
        source = self.service.active_profile()
        name = simpledialog.askstring(
            "Duplicar perfil",
            "Nombre del nuevo perfil:",
            initialvalue=self._unique_profile_name(f"Copia de {source}"),
            parent=self.root,
        )
        if name is None:
            return
        try:
            created = self.service.duplicate_profile(source, name)
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            return
        self.refresh()
        self._flash_status(
            f"Perfil «{created}» creado a partir de «{source}»."
        )

    def rename_profile(self) -> None:
        current = self.service.active_profile()
        name = simpledialog.askstring(
            "Renombrar perfil",
            "Nuevo nombre:",
            initialvalue=current,
            parent=self.root,
        )
        if name is None or name == current:
            return
        try:
            renamed = self.service.rename_profile(current, name)
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            return
        self.refresh()
        self._flash_status(
            f"Perfil «{current}» renombrado a «{renamed}»."
        )

    def delete_profile(self) -> None:
        name = self.service.active_profile()
        if len(self.service.profiles()) <= 1:
            messagebox.showinfo(
                "Eliminar perfil",
                "Debe existir al menos un perfil.",
                parent=self.root,
            )
            return
        confirmed = messagebox.askyesno(
            "Eliminar perfil",
            (
                f"¿Eliminar el perfil «{name}» y todas sus "
                "asignaciones?"
            ),
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            removed = self.service.delete_profile(name)
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            return
        if removed:
            self.refresh()
            self._flash_status(f"Perfil «{name}» eliminado.")

    def profile_changed(self, name: str) -> None:
        self.refresh()
        self._flash_status(f"Perfil «{name}» activado.")

    def _unique_profile_name(self, base: str) -> str:
        existing = {name.casefold() for name in self.service.profiles()}
        candidate = base
        index = 2
        while candidate.casefold() in existing:
            candidate = f"{base} {index}"
            index += 1
        return candidate

    def add_mapping(self) -> None:
        profile_name = self.service.active_profile()
        profile = self.service.snapshot().profile_for(profile_name)
        if profile is None:
            return
        taken = {mapping.button for mapping in profile.mappings}
        dialog = MappingDialog(
            self.root,
            "Nueva asignación",
            None,
            taken,
            service=self.service,
        )
        self.root.wait_window(dialog)
        result = dialog.result
        if result is None:
            return
        existing = profile.mapping_for(result.button)
        if existing is not None:
            replace = messagebox.askyesno(
                "Reemplazar asignación",
                (
                    f"Ya existe una asignación para "
                    f"{BUTTON_LABELS[result.button]}.\n\n"
                    "¿Quieres reemplazarla?"
                ),
                parent=self.root,
            )
            if not replace:
                return
        try:
            self.service.set_mapping(result, profile_name)
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            return
        self.refresh()
        self._flash_status("Asignación guardada.")

    def edit_mapping(self) -> None:
        selected = self._selected_button()
        if selected is None:
            return
        profile_name = self.service.active_profile()
        profile = self.service.snapshot().profile_for(profile_name)
        if profile is None:
            return
        current = profile.mapping_for(selected)
        if current is None:
            return
        dialog = MappingDialog(
            self.root,
            "Editar asignación",
            current,
            {mapping.button for mapping in profile.mappings},
            service=self.service,
        )
        self.root.wait_window(dialog)
        result = dialog.result
        if result is None:
            return
        if result.button != current.button:
            occupied = profile.mapping_for(result.button)
            if occupied is not None:
                replace = messagebox.askyesno(
                    "Reemplazar asignación",
                    (
                        f"Ya existe una asignación para "
                        f"{BUTTON_LABELS[result.button]}.\n\n"
                        "¿Quieres reemplazarla?"
                    ),
                    parent=self.root,
                )
                if not replace:
                    return
        try:
            self.service.replace_mapping(
                current.button,
                result,
                profile_name,
            )
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            return
        self.refresh()
        self._flash_status("Asignación actualizada.")

    def delete_mapping(self) -> None:
        selected = self._selected_button()
        if selected is None:
            return
        profile_name = self.service.active_profile()
        confirmed = messagebox.askyesno(
            "Eliminar asignación",
            (
                f"¿Eliminar la asignación de "
                f"{BUTTON_LABELS[selected]}?"
            ),
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            removed = self.service.remove_mapping(selected, profile_name)
        except OSError as exc:
            self._show_error(str(exc))
            return
        if removed:
            self.refresh()
            self._flash_status("Asignación eliminada.")

    def toggle_mapping(self) -> None:
        selected = self._selected_button()
        if selected is None:
            return
        profile_name = self.service.active_profile()
        profile = self.service.snapshot().profile_for(profile_name)
        mapping = profile.mapping_for(selected) if profile else None
        if mapping is None:
            return
        try:
            changed = self.service.set_mapping_enabled(
                selected,
                not mapping.enabled,
                profile_name,
            )
        except OSError as exc:
            self._show_error(str(exc))
            return
        if changed:
            self.refresh()
            self._flash_status(
                "Asignación activada."
                if not mapping.enabled
                else "Asignación desactivada."
            )

    def _on_tree_select(self, _event=None) -> None:
        self._update_selection_buttons()

    def _on_tree_double_click(self, _event=None) -> None:
        if self._selected_button() is not None:
            self.edit_mapping()

    def _selected_button(self) -> str | None:
        selection = self.tree.selection()
        if not selection:
            return None
        return selection[0]

    def _update_selection_buttons(self) -> None:
        mapping = None
        selected = self._selected_button()
        if selected is not None:
            mapping = self.service.snapshot().mapping_for(selected)
        state = "normal" if mapping is not None else "disabled"
        self.edit_button.configure(state=state)
        self.delete_button.configure(state=state)
        self.toggle_button.configure(state=state)
        if mapping is None:
            self.toggle_button.configure(text="Activar / Desactivar")
        elif mapping.enabled:
            self.toggle_button.configure(text="Desactivar")
        else:
            self.toggle_button.configure(text="Activar")

    def _toggle_suppress(self) -> None:
        desired = self.suppress_var.get()
        profile_name = self.service.active_profile()
        try:
            self.service.set_suppress_original(desired, profile_name)
        except OSError as exc:
            self.suppress_var.set(not desired)
            self._show_error(str(exc))
            return
        self._flash_status(
            "El botón original será reemplazado."
            if desired
            else "Se ejecutará también la función original del botón."
        )

    def _load_autostart(self) -> None:
        try:
            self.autostart_var.set(autostart.is_enabled())
        except Exception:
            self.autostart_var.set(False)
            self.autostart_check.configure(state="disabled")

    def _toggle_autostart(self) -> None:
        desired = self.autostart_var.get()
        try:
            autostart.set_enabled(desired)
        except Exception as exc:
            self.autostart_var.set(not desired)
            self._show_error(str(exc))
            return
        self._flash_status(
            "La aplicación se iniciará con Windows."
            if desired
            else "El inicio automático con Windows fue desactivado."
        )

    def _open_config_folder(self) -> None:
        try:
            os.startfile(str(self.service.config_file.parent))
        except OSError as exc:
            self._show_error(str(exc))

    def _show_error(self, message: str) -> None:
        messagebox.showerror("Error", message, parent=self.root)

    def _flash_status(self, text: str, error: bool = False) -> None:
        if self._status_after is not None:
            self.root.after_cancel(self._status_after)
        self._set_status(text, error)
        self._status_after = self.root.after(4000, self._restore_status)

    def _restore_status(self) -> None:
        self._status_after = None
        text, error = self._default_status()
        self._set_status(text, error)

    def _set_status(self, text: str, error: bool = False) -> None:
        self.status_var.set(text)
        self.status_label.configure(
            foreground=ERROR_COLOR if error else STATUS_COLOR
        )

    def _default_status(self) -> tuple[str, bool]:
        if self._hook_error and not self.service.hook_running:
            return (
                "El escucha global no está activo. Revisa el registro de "
                "errores.",
                True,
            )
        profile = self.service.active_profile()
        active = self.service.active_count()
        if active == 0:
            return (
                f"Perfil «{profile}» sin asignaciones activas. La aplicación "
                "sigue lista en segundo plano.",
                False,
            )
        if active == 1:
            return (
                f"Perfil «{profile}»: 1 asignación activa en segundo plano.",
                False,
            )
        return (
            f"Perfil «{profile}»: {active} asignaciones activas en segundo "
            "plano.",
            False,
        )


class MappingDialog(tk.Toplevel):
    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        mapping: Mapping | None,
        taken_buttons: set[str],
        service: AppService | None = None,
    ) -> None:
        super().__init__(parent)
        self.result: Mapping | None = None
        self._mapping = mapping
        self._taken_buttons = taken_buttons
        self._service = service
        self._keys: tuple[str, ...] | None = (
            mapping.keys if mapping is not None else None
        )
        self._previous_keys: tuple[str, ...] | None = None
        self._capturing = False
        self._held: set[str] = set()
        self._label_to_button = {
            BUTTON_LABELS[button]: button for button in BUTTONS
        }
        self._button_to_label = {
            button: label for label, button in self._label_to_button.items()
        }
        self._mouse_queue: queue.Queue[str] = queue.Queue()
        self._capturing_mouse = False
        self._mouse_poll: str | None = None
        self._mouse_previous_label: str | None = None
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._build()
        self._center(parent)
        self.grab_set()
        self.hotkey_entry.bind("<KeyPress>", self._on_key_press)
        self.hotkey_entry.bind("<KeyRelease>", self._on_key_release)
        self.bind("<Escape>", self._on_escape)
        self.bind("<ButtonPress>", self._on_mouse_press_fallback)
        self.after(50, self._focus_initial)

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        container = ttk.Frame(self, padding=20)
        container.grid(row=0, column=0, sticky="nsew")
        container.columnconfigure(0, weight=1)

        ttk.Label(container, text="Botón del mouse").grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="w",
        )
        button_row = ttk.Frame(container)
        button_row.grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(4, 4),
        )
        button_row.columnconfigure(0, weight=1)
        self.button_var = tk.StringVar()
        self.button_combo = ttk.Combobox(
            button_row,
            values=list(self._label_to_button.keys()),
            state="readonly",
            textvariable=self.button_var,
        )
        self.button_combo.grid(row=0, column=0, sticky="ew")
        self.detect_button = ttk.Button(
            button_row,
            text="Detectar botón",
            command=self._toggle_mouse_capture,
        )
        self.detect_button.grid(row=0, column=1, padx=(8, 0))
        if self._mapping is not None:
            self.button_var.set(
                self._button_to_label[self._mapping.button]
            )
        else:
            available = [
                button for button in BUTTONS
                if button not in self._taken_buttons
            ]
            chosen = available[0] if available else BUTTONS[0]
            self.button_var.set(self._button_to_label[chosen])

        self.mouse_hint_var = tk.StringVar(
            value=(
                "Puedes elegir el botón en la lista o pulsar «Detectar "
                "botón» y hacer clic con el botón que quieras asignar."
            )
        )
        self.mouse_hint_label = ttk.Label(
            container,
            textvariable=self.mouse_hint_var,
            foreground=MUTED_COLOR,
            wraplength=450,
            justify="left",
        )
        self.mouse_hint_label.grid(
            row=2,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 12),
        )

        ttk.Label(container, text="Combinación de teclas").grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="w",
        )
        hotkey_row = ttk.Frame(container)
        hotkey_row.grid(
            row=4,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(4, 4),
        )
        hotkey_row.columnconfigure(0, weight=1)
        self.hotkey_var = tk.StringVar(
            value=format_hotkey(self._keys) if self._keys else ""
        )
        self.hotkey_entry = ttk.Entry(
            hotkey_row,
            textvariable=self.hotkey_var,
            state="readonly",
            width=30,
        )
        self.hotkey_entry.grid(row=0, column=0, sticky="ew")
        self.capture_button = ttk.Button(
            hotkey_row,
            text="Capturar combinación",
            command=self._toggle_capture,
        )
        self.capture_button.grid(row=0, column=1, padx=(8, 0))

        self.hint_var = tk.StringVar(value=self._key_idle_hint())
        self.hint_label = ttk.Label(
            container,
            textvariable=self.hint_var,
            foreground=MUTED_COLOR,
            wraplength=450,
            justify="left",
        )
        self.hint_label.grid(
            row=5,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 12),
        )

        self.enabled_var = tk.BooleanVar(
            value=self._mapping.enabled if self._mapping else True
        )
        self.enabled_check = ttk.Checkbutton(
            container,
            text="Asignación activa",
            variable=self.enabled_var,
        )
        self.enabled_check.grid(
            row=6,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 16),
        )

        buttons = ttk.Frame(container)
        buttons.grid(row=7, column=0, columnspan=2, sticky="e")
        ttk.Button(
            buttons,
            text="Cancelar",
            command=self.destroy,
        ).pack(side="left", padx=(0, 8))
        self.save_button = ttk.Button(
            buttons,
            text="Guardar",
            command=self._save,
            state="normal" if self._keys else "disabled",
        )
        self.save_button.pack(side="left")

    def _center(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        parent.update_idletasks()
        width = self.winfo_reqwidth()
        height = self.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _focus_initial(self) -> None:
        self.hotkey_entry.focus_set()

    def _toggle_capture(self) -> None:
        if self._capturing:
            self._cancel_capture()
            return
        if self._capturing_mouse:
            self._cancel_mouse_capture()
        self._previous_keys = self._keys
        self._keys = None
        self._capturing = True
        self._held.clear()
        self.capture_button.configure(text="Cancelar captura")
        self.hotkey_var.set("Esperando…")
        self.hint_var.set(
            "Pulsa ahora la tecla o combinación. Pulsa Esc para cancelar."
        )
        self.save_button.configure(state="disabled")
        self.button_combo.configure(state="disabled")
        self.enabled_check.configure(state="disabled")
        self.hotkey_entry.focus_set()

    def _cancel_capture(self) -> None:
        self._capturing = False
        self._held.clear()
        self._keys = self._previous_keys
        self._previous_keys = None
        self.capture_button.configure(text="Capturar combinación")
        self.hotkey_var.set(format_hotkey(self._keys) if self._keys else "")
        self.hint_var.set(self._key_idle_hint())
        self.save_button.configure(
            state="normal" if self._keys else "disabled"
        )
        self.button_combo.configure(state="readonly")
        self.enabled_check.configure(state="normal")

    def _finish_capture(self) -> None:
        self._capturing = False
        self._held.clear()
        self._previous_keys = None
        self.capture_button.configure(text="Capturar de nuevo")
        self.hotkey_var.set(format_hotkey(self._keys) if self._keys else "")
        self.hint_var.set("")
        self.save_button.configure(
            state="normal" if self._keys else "disabled"
        )
        self.button_combo.configure(state="readonly")
        self.enabled_check.configure(state="normal")

    def _mouse_idle_hint(self) -> str:
        return (
            "Puedes elegir el botón en la lista o pulsar «Detectar botón» "
            "y hacer clic con el botón que quieras asignar."
        )

    def _key_idle_hint(self) -> str:
        return (
            "Pulsa «Capturar combinación» y después las teclas que "
            "quieras asignar."
        )

    def _toggle_mouse_capture(self) -> None:
        if self._capturing_mouse:
            self._cancel_mouse_capture()
            return
        if self._capturing:
            self._cancel_capture()
        self._drain_mouse_queue()
        started = False
        if self._service is not None:
            started = self._service.capture_next_button(
                self._mouse_queue.put,
            )
        if not started:
            self.mouse_hint_var.set(
                "No se pudo activar la detección del ratón porque el "
                "escucha global no está en marcha. Elige el botón en la "
                "lista."
            )
            return
        self._capturing_mouse = True
        self._mouse_previous_label = self.button_var.get()
        self.detect_button.configure(text="Cancelar detección")
        self.button_combo.configure(state="disabled")
        self.capture_button.configure(state="disabled")
        self.save_button.configure(state="disabled")
        self.enabled_check.configure(state="disabled")
        self.mouse_hint_var.set(
            "Pulsa ahora el botón del ratón que quieras asignar. "
            "Pulsa Esc para cancelar."
        )
        self.hint_var.set("")
        self._mouse_poll = self.after(40, self._poll_mouse_capture)

    def _poll_mouse_capture(self) -> None:
        self._mouse_poll = None
        if not self._capturing_mouse:
            return
        try:
            button = self._mouse_queue.get_nowait()
        except queue.Empty:
            self._mouse_poll = self.after(40, self._poll_mouse_capture)
            return
        self._finish_mouse_capture(button)

    def _finish_mouse_capture(self, button: str) -> None:
        if not self._capturing_mouse:
            return
        self._stop_mouse_capture()
        self._mouse_previous_label = None
        self.detect_button.configure(text="Detectar botón")
        self._restore_after_mouse_capture()
        self._restore_key_hint()
        if button not in self._button_to_label:
            self.mouse_hint_var.set(
                "Ese botón no se puede asignar. Prueba con X1, X2 o la "
                "rueda."
            )
            return
        self.button_var.set(self._button_to_label[button])
        already_assigned = (
            button in self._taken_buttons
            and (self._mapping is None or button != self._mapping.button)
        )
        if already_assigned:
            self.mouse_hint_var.set(
                f"{BUTTON_LABELS[button]} ya tiene una asignación en este "
                "perfil. Al guardar se te preguntará si quieres "
                "reemplazarla."
            )
        else:
            self.mouse_hint_var.set(
                f"Detectado: {BUTTON_LABELS[button]}."
            )

    def _cancel_mouse_capture(self) -> None:
        if not self._capturing_mouse:
            return
        self._stop_mouse_capture()
        previous = self._mouse_previous_label
        self._mouse_previous_label = None
        if previous is not None:
            self.button_var.set(previous)
        self.detect_button.configure(text="Detectar botón")
        self._restore_after_mouse_capture()
        self.mouse_hint_var.set(self._mouse_idle_hint())
        self._restore_key_hint()

    def _restore_key_hint(self) -> None:
        self.hint_var.set("" if self._keys else self._key_idle_hint())

    def _stop_mouse_capture(self) -> None:
        self._capturing_mouse = False
        if self._mouse_poll is not None:
            self.after_cancel(self._mouse_poll)
            self._mouse_poll = None
        if self._service is not None:
            self._service.cancel_button_capture()
        self._drain_mouse_queue()

    def _drain_mouse_queue(self) -> None:
        while True:
            try:
                self._mouse_queue.get_nowait()
            except queue.Empty:
                return

    def _restore_after_mouse_capture(self) -> None:
        self.button_combo.configure(state="readonly")
        self.capture_button.configure(state="normal")
        self.save_button.configure(
            state="normal" if self._keys else "disabled"
        )
        self.enabled_check.configure(state="normal")

    def _on_mouse_press_fallback(self, event: tk.Event) -> str | None:
        if not self._capturing_mouse:
            return None
        if event.num == 2:
            self._finish_mouse_capture("middle")
            return "break"
        return None

    def _update_preview(self) -> None:
        if self._held:
            self.hotkey_var.set(
                f"{format_modifiers(self._held)} + …"
            )
        else:
            self.hotkey_var.set("Esperando…")

    def _on_escape(self, _event: tk.Event) -> str:
        if self._capturing:
            self._cancel_capture()
        elif self._capturing_mouse:
            self._cancel_mouse_capture()
        else:
            self.destroy()
        return "break"

    def _on_key_press(self, event: tk.Event) -> str | None:
        if not self._capturing:
            return None
        modifier = modifier_from_keysym(event.keysym)
        if modifier is not None:
            self._held.add(modifier)
            self._update_preview()
            return "break"
        if event.keysym == "Escape":
            self._cancel_capture()
            return "break"
        token = keysym_to_token(event.keysym, event.char)
        if token is None:
            return "break"
        modifiers = set(self._held)
        state = int(event.state)
        if state & 0x0001:
            modifiers.add("shift")
        if state & 0x0004:
            modifiers.add("ctrl")
        if state & 0x0008 or state & 0x20000:
            modifiers.add("alt")
        if state & 0x0040:
            modifiers.add("win")
        keys = capture_to_keys(modifiers, token)
        if keys is None:
            return "break"
        self._keys = keys
        self._finish_capture()
        return "break"

    def _on_key_release(self, event: tk.Event) -> None:
        if not self._capturing:
            return
        modifier = modifier_from_keysym(event.keysym)
        if modifier is not None:
            self._held.discard(modifier)
            self._update_preview()

    def _save(self) -> None:
        if self._keys is None:
            return
        button = self._label_to_button[self.button_var.get()]
        self.result = Mapping(
            button=button,
            keys=self._keys,
            enabled=self.enabled_var.get(),
        )
        self.destroy()

    def destroy(self) -> None:
        self._stop_mouse_capture()
        super().destroy()

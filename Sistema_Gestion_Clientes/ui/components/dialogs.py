# Conservamos las referencias de tipos sin importar la aplicación propietaria de los diálogos.
from __future__ import annotations
# Describimos callbacks opcionales para confirmaciones y notificaciones reutilizables.
from typing import Any, Callable, Optional
# Creamos ventanas modales nativas con el mismo tema que la aplicación.
import customtkinter as ctk
# Compartimos colores, fuentes y botones entre los diálogos y sus pantallas de origen.
from ui.theme import BG_CARD, BG_MAIN, COLOR_DANGER, COLOR_WARNING, TEXT_PRIMARY, TEXT_SECONDARY, button, font
# Implementamos una ventana modal reutilizable sin ciclos de espera que bloqueen tareas en segundo plano.
class MessageDialog(ctk.CTkToplevel):
    # Recibimos el texto y una acción opcional que se ejecuta solamente después de confirmar.
    def __init__(self, master: Any, title: str, message: str, on_confirm: Optional[Callable[[], None]] = None, danger: bool = False) -> None:
        # Creamos una ventana hija para que el sistema operativo la agrupe con la aplicación.
        super().__init__(master)
        # Guardamos el callback para llamarlo una sola vez al cerrar con confirmación.
        self.on_confirm: Optional[Callable[[], None]] = on_confirm
        # Evitamos ejecutar la acción dos veces por eventos repetidos de teclado o ratón.
        self.resolved: bool = False
        # Recordamos el modal previo para devolverle exclusividad si este aviso aparece sobre una edición.
        self.previous_grab: Any = master.grab_current()
        # Establecemos el título visible y el fondo oscuro del diálogo.
        self.title(title)
        # Aplicamos el fondo principal para un acabado coherente con la ventana raíz.
        self.configure(fg_color=BG_MAIN)
        # Permitimos texto extenso sin que los botones salgan de la ventana.
        self.geometry("520x350")
        # Fijamos un mínimo que conserve el espacio de lectura y las acciones.
        self.minsize(440, 300)
        # Asociamos el diálogo con la ventana raíz correcta incluso desde otro panel.
        self.transient(master.winfo_toplevel())
        # Damos al área del mensaje el espacio vertical disponible.
        self.grid_rowconfigure(1, weight=1)
        # Expandimos el contenido hasta los márgenes horizontales.
        self.grid_columnconfigure(0, weight=1)
        # Mostramos la intención del diálogo antes de los detalles.
        ctk.CTkLabel(self, text=title, text_color=COLOR_DANGER if danger else TEXT_PRIMARY, font=font(20, True), anchor="w").grid(row=0, column=0, sticky="ew", padx=28, pady=(25, 15))
        # Usamos texto desplazable para mostrar también rutas y mensajes largos sin recortes.
        body: ctk.CTkTextbox = ctk.CTkTextbox(self, fg_color=BG_CARD, text_color=TEXT_SECONDARY, font=font(13), corner_radius=10, wrap="word", height=130)
        # Situamos el contenido entre el encabezado y la botonera fija.
        body.grid(row=1, column=0, sticky="nsew", padx=28)
        # Insertamos el mensaje como contenido de lectura y nunca lo ejecutamos.
        body.insert("1.0", message)
        # Impedimos cambios accidentales en el texto informativo.
        body.configure(state="disabled")
        # Agrupamos las acciones en una fila orientada a la derecha.
        actions: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Conservamos espacio alrededor de los botones para facilitar su uso.
        actions.grid(row=2, column=0, sticky="e", padx=28, pady=24)
        # Ofrecemos cancelación solamente cuando existe una operación pendiente de confirmar.
        if on_confirm is not None:
            # Cancelar simplemente cierra la ventana sin ejecutar ningún callback.
            button(actions, "Cancelar", self.dismiss, secondary=True, width=115).pack(side="left", padx=(0, 10))
        # La acción principal confirma el trabajo o cierra una notificación informativa.
        self.primary_button: ctk.CTkButton = button(actions, "Confirmar" if on_confirm is not None else "Entendido", self.accept, danger=danger, width=135)
        # Mostramos la acción primaria junto a cancelar o como único botón.
        self.primary_button.pack(side="left")
        # Tratar el cierre del sistema como cancelar evita ejecutar acciones involuntarias.
        self.protocol("WM_DELETE_WINDOW", self.dismiss)
        # Escape cancela el diálogo de forma accesible desde el teclado.
        self.bind("<Escape>", self._escape)
        # Retrasamos el foco hasta que Tk haya materializado la ventana modal.
        self.after(80, self._activate)
    # Activamos el bloqueo modal después de que exista una ventana visible.
    def _activate(self) -> None:
        # Evitamos manipular una ventana que haya sido cerrada inmediatamente.
        if self.winfo_exists():
            # Impedimos interacción con el propietario mientras hay una decisión pendiente.
            self.grab_set()
            # Damos foco al botón para facilitar la lectura con teclado.
            self.primary_button.focus_set()
    # Traducimos Escape al mismo flujo de cancelación que la cruz del sistema.
    def _escape(self, event: Any) -> None:
        # Descartamos el diálogo sin efectos secundarios de negocio.
        self.dismiss()
    # Cerramos una confirmación sin ejecutar su acción.
    def dismiss(self) -> None:
        # Marcamos resuelto antes de destruir para bloquear eventos tardíos.
        self.resolved = True
        # Liberamos el bloqueo modal que mantiene Tk sobre esta ventana.
        self.grab_release()
        # Eliminamos la ventana y sus controles gráficos.
        self.destroy()
        # Un aviso anidado debe devolver el bloqueo al editor que todavía permanece abierto.
        if self.previous_grab is not None and self.previous_grab.winfo_exists():
            # Conservamos la modalidad original al cerrar únicamente el mensaje hijo.
            self.previous_grab.grab_set()
    # Ejecutamos la acción confirmada como máximo una vez.
    def accept(self) -> None:
        # Ignoramos eventos duplicados si el diálogo ya se resolvió.
        if self.resolved:
            # Interrumpimos el flujo antes de repetir la operación.
            return
        # Guardamos el callback antes de destruir el contenedor.
        callback: Optional[Callable[[], None]] = self.on_confirm
        # Cerramos primero para permitir que la acción abra otra ventana si lo necesita.
        self.dismiss()
        # Las notificaciones informativas no necesitan ejecutar ningún trabajo posterior.
        if callback is not None:
            # Invocamos la acción únicamente después de la confirmación explícita.
            callback()
# Abrimos una confirmación crítica sin bloquear el bucle principal de eventos.
def confirm(master: Any, title: str, message: str, on_confirm: Callable[[], None]) -> MessageDialog:
    # Devolvemos la instancia para permitir pruebas y gestión del ciclo de vida.
    return MessageDialog(master, title, message, on_confirm=on_confirm, danger=True)
# Mostramos errores amigables preservando el mismo lenguaje visual de la aplicación.
def show_error(master: Any, message: str, title: str = "No se pudo completar la operación") -> MessageDialog:
    # El usuario puede leer el detalle y cerrar el aviso sin perder los datos del formulario.
    return MessageDialog(master, title, message, danger=True)
# Mostramos información adicional cuando un aviso breve no permite explicar el resultado.
def show_info(master: Any, title: str, message: str) -> MessageDialog:
    # Mantenemos el mensaje modal para resultados que requieren lectura consciente.
    return MessageDialog(master, title, message)

# Posponemos referencias de tipos para conservar dependencias simples entre módulos.
from __future__ import annotations
# Los enlaces parciales transportan copias de datos al trabajador sin acceder a Tk desde otro hilo.
from functools import partial
# Permitimos el contrato público de la aplicación y registros heterogéneos del controlador.
from typing import Any
# Construimos una vista nativa que se integra en el contenedor principal.
import customtkinter as ctk
# Reutilizamos el formulario completo para mantener consistencia con la edición.
from ui.components.client_form import ClientForm
# Mostramos fallos de validación o almacenamiento mediante un modal amigable.
from ui.components.dialogs import show_error
# Compartimos estructura visual y acciones con las demás pantallas.
from ui.theme import BG_MAIN, COLOR_SUCCESS, TEXT_SECONDARY, button, font, page_header
# Encapsulamos el flujo de alta sin incluir SQL ni validaciones duplicadas en la vista.
class RegisterView(ctk.CTkFrame):
    # Recibimos el contenedor gráfico y el contrato de tareas asíncronas de la aplicación.
    def __init__(self, master: ctk.CTkFrame, app: Any) -> None:
        # El área de trabajo hereda el fondo principal y ocupa el espacio disponible.
        super().__init__(master, fg_color=BG_MAIN, corner_radius=0)
        # Guardamos acceso al controlador y los servicios de notificación.
        self.app: Any = app
        # Bloqueamos solicitudes duplicadas hasta recibir un resultado definitivo.
        self.saving: bool = False
        # Permitimos que el formulario crezca horizontalmente.
        self.grid_columnconfigure(0, weight=1)
        # Reservamos el espacio vertical flexible para los campos desplazables.
        self.grid_rowconfigure(1, weight=1)
        # Explicamos el propósito de la pantalla antes de mostrar las entradas.
        page_header(self, "RELACIONES / NUEVO CLIENTE", "Una nueva conexión", "Organiza sus datos desde el primer contacto.").grid(row=0, column=0, sticky="ew", padx=30, pady=(28, 22))
        # Creamos el componente reutilizable con todos los campos solicitados.
        self.form: ClientForm = ClientForm(self)
        # El formulario utiliza la altura restante y mantiene sus campos accesibles por scroll.
        self.form.grid(row=1, column=0, sticky="nsew", padx=30)
        # Separamos las acciones del área desplazable para mantenerlas siempre accesibles.
        actions: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Situamos la botonera al pie con márgenes homogéneos.
        actions.grid(row=2, column=0, sticky="ew", padx=30, pady=22)
        # El mensaje de estado ocupa el espacio entre los bordes y las acciones.
        actions.grid_columnconfigure(0, weight=1)
        # Explicamos la política de almacenamiento sin añadir fricción al registro.
        self.status_label: ctk.CTkLabel = ctk.CTkLabel(actions, text="Tus datos se guardan en este equipo.", text_color=TEXT_SECONDARY, font=font(11), anchor="w")
        # Permitimos que el texto acompañe las acciones sin desplazarlas.
        self.status_label.grid(row=0, column=0, sticky="w")
        # Ofrecemos una limpieza explícita sin realizar ninguna operación sobre la base de datos.
        self.clear_button: ctk.CTkButton = button(actions, "Limpiar formulario", self.clear, secondary=True, width=145)
        # Colocamos la limpieza antes de guardar para destacar la acción final a la derecha.
        self.clear_button.grid(row=0, column=1, padx=(10, 10))
        # Guardar inicia validación y persistencia a través del controlador.
        self.save_button: ctk.CTkButton = button(actions, "Guardar cliente", self.save, width=160)
        # Mantenemos el botón principal visible incluso cuando el formulario se desplaza.
        self.save_button.grid(row=0, column=2)
    # Al volver a esta pantalla conservamos borradores que todavía no se guardaron.
    def refresh(self) -> None:
        # Restauramos el mensaje neutro si no existe una operación en curso.
        if not self.saving:
            # Evitamos borrar campos para permitir navegar y volver durante una captura.
            self.status_label.configure(text="Tus datos se guardan en este equipo.", text_color=TEXT_SECONDARY)
    # Limpiamos el borrador solamente mediante una acción explícita del usuario.
    def clear(self) -> None:
        # Impedimos que una limpieza coincida con un guardado todavía pendiente.
        if not self.saving:
            # Restablecemos todos los campos y devolvemos el foco al nombre.
            self.form.reset()
    # Iniciamos un alta con una instantánea de los datos capturados en el hilo gráfico.
    def save(self) -> None:
        # Ignoramos clics repetidos hasta completar la solicitud anterior.
        if self.saving:
            # Salimos antes de duplicar una operación de creación.
            return
        # Copiamos los datos antes de entregar el trabajo al ejecutor de la aplicación.
        data: dict[str, str] = self.form.form_data()
        # Reflejamos visualmente que el guardado ha comenzado.
        self._set_saving(True)
        # La aplicación ejecuta validación y base de datos fuera del hilo gráfico.
        self.app.run_task(partial(self.app.controller.create_client, data), self._saved, self._failed)
    # Aplicamos un bloqueo consistente durante la operación para evitar carreras de edición.
    def _set_saving(self, saving: bool) -> None:
        # Conservamos el estado para proteger también los eventos programáticos.
        self.saving = saving
        # Bloqueamos los campos mientras su copia está siendo procesada.
        self.form.set_enabled(not saving)
        # El botón explica por qué no admite otro clic temporalmente.
        self.save_button.configure(state="disabled" if saving else "normal", text="Guardando…" if saving else "Guardar cliente")
        # Evitamos limpiar el formulario antes de saber si los datos se guardaron.
        self.clear_button.configure(state="disabled" if saving else "normal")
    # Actualizamos el formulario cuando el controlador confirma la inserción completa.
    def _saved(self, client: dict[str, Any]) -> None:
        # Rehabilitamos los campos antes de intentar restablecer su contenido.
        self._set_saving(False)
        # Preparamos el formulario para capturar un nuevo cliente.
        self.form.reset()
        # Identificamos el registro creado para dar certeza sobre el resultado.
        self.status_label.configure(text=f"Guardado · {client['codigo_cliente']}", text_color=COLOR_SUCCESS)
        # Delegamos la notificación animada de éxito a la ventana raíz.
        self.app.notify(f"Cliente {client['nombre']} registrado correctamente.")
    # Conservamos los datos introducidos cuando ocurre un error de validación o persistencia.
    def _failed(self, error: Exception) -> None:
        # Permitimos corregir y volver a intentar después de recibir el fallo.
        self._set_saving(False)
        # Mostramos la explicación del controlador sin perder el borrador de trabajo.
        self.app.handle_error(error)

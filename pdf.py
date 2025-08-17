import tkinter as tk
from tkinter import filedialog, messagebox
import fitz  # PyMuPDF
from PIL import Image, ImageTk
import io

class ResponsivePDFViewer:
    def __init__(self, root):
        self.root = root
        self.root.title("Visor PDF Adaptable")
        self.root.geometry("1024x600")
        self.root.configure(bg="#333")

        # --- Propiedades del documento ---
        self.pdf_document = None
        self.current_page = 0
        self.total_pages = 0
        self.zoom_level = 1.0
        self.photo_images = []  # Mantiene referencias a las imágenes para evitar que el recolector de basura las borre

        # --- Variables para gestos táctiles ---
        self.swipe_start_x = 0
        self.SWIPE_THRESHOLD = 50  # Píxeles a deslizar para que cuente como un gesto

        # --- Configuración de la Interfaz ---
        self.setup_ui()

        # --- Bindeo de eventos ---
        self.canvas.bind("<Configure>", self.on_resize)  # Evento que se dispara al redimensionar la ventana
        self.root.bind("<Left>", lambda e: self.change_page(-1))
        self.root.bind("<Right>", lambda e: self.change_page(1))
        
        # Bindeos para gestos táctiles y de ratón (deslizar)
        self.canvas.bind("<Button-1>", self.start_swipe)
        self.canvas.bind("<B1-Motion>", self.perform_swipe)

    def setup_ui(self):
        # --- Frame superior para controles ---
        top_frame = tk.Frame(self.root, bg="#2c2c2c")
        top_frame.pack(side="top", fill="x", padx=10, pady=5)
        top_frame.grid_columnconfigure(1, weight=1) # Permite que la etiqueta de la página se expanda

        self.btn_open = tk.Button(top_frame, text="Abrir", command=self.open_pdf, bg="#4a4a4a", fg="white", relief="flat")
        self.btn_open.grid(row=0, column=0, padx=5)

        self.page_label = tk.Label(top_frame, text="Página: -/-", bg="#2c2c2c", fg="white", font=("Arial", 12))
        self.page_label.grid(row=0, column=1, sticky="ew")

        self.btn_zoom_out = tk.Button(top_frame, text="-", command=self.zoom_out, state="disabled", width=3, bg="#4a4a4a", fg="white", relief="flat")
        self.btn_zoom_out.grid(row=0, column=2, padx=(5,0))
        
        self.btn_zoom_in = tk.Button(top_frame, text="+", command=self.zoom_in, state="disabled", width=3, bg="#4a4a4a", fg="white", relief="flat")
        self.btn_zoom_in.grid(row=0, column=3, padx=(0,5))

        # --- Canvas para mostrar el PDF ---
        self.canvas = tk.Canvas(self.root, bg="#333", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=10, pady=10)

    def is_wide_screen(self):
        """ Determina si el layout debe ser de libro (ancho) o de una sola página (estrecho). """
        # Umbral: si el ancho es al menos 1.2 veces el alto, lo consideramos ancho.
        return self.canvas.winfo_width() > self.canvas.winfo_height() * 1.2

    def on_resize(self, event=None):
        """ Se ejecuta al cambiar el tamaño de la ventana para redibujar las páginas. """
        if self.pdf_document:
            self.display_current_view()
    
    def open_pdf(self):
        file_path = filedialog.askopenfilename(filetypes=[("PDF Files", "*.pdf")])
        if not file_path:
            return
        try:
            self.pdf_document = fitz.open(file_path)
            self.total_pages = len(self.pdf_document)
            self.current_page = 0
            self.zoom_level = 1.0
            self.display_current_view()
            self.update_controls_state()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el archivo PDF.\n{e}")

    def display_current_view(self):
        """ Decide si mostrar una o dos páginas según el tamaño de la ventana. """
        self.canvas.delete("all")
        self.photo_images.clear()

        if self.is_wide_screen():
            self.display_book_view()
        else:
            self.display_single_page_view()
        
        self.update_page_label()

    def display_single_page_view(self):
        """ Muestra una sola página, optimizado para pantallas verticales (móviles). """
        if self.current_page >= self.total_pages:
            return
            
        page_img = self.render_page_to_image(self.current_page)
        if page_img:
            self.photo_images.append(page_img)
            self.canvas.create_image(self.canvas.winfo_width() / 2, self.canvas.winfo_height() / 2, image=page_img, anchor="center")

    def display_book_view(self):
        """ Muestra dos páginas, como un libro abierto, para pantallas anchas. """
        # Asegurarse de que la página izquierda sea siempre par para una vista de libro natural
        if self.current_page % 2 != 0:
            self.current_page -= 1
        
        win_w, win_h = self.canvas.winfo_width(), self.canvas.winfo_height()
        
        # Página izquierda
        if self.current_page < self.total_pages:
            img_left = self.render_page_to_image(self.current_page)
            if img_left:
                self.photo_images.append(img_left)
                self.canvas.create_image(win_w / 2 - 10, win_h / 2, image=img_left, anchor="e")

        # Página derecha
        if self.current_page + 1 < self.total_pages:
            img_right = self.render_page_to_image(self.current_page + 1)
            if img_right:
                self.photo_images.append(img_right)
                self.canvas.create_image(win_w / 2 + 10, win_h / 2, image=img_right, anchor="w")

        # Línea central que simula el lomo
        self.canvas.create_line(win_w / 2, 10, win_w / 2, win_h - 10, fill="#1c1c1c", width=2)
        
    def render_page_to_image(self, page_number):
        """ Convierte una página de PDF en un objeto de imagen de Tkinter. """
        try:
            page = self.pdf_document.load_page(page_number)
            
            # Ajustar el zoom para que la página quepa en el canvas
            page_w, page_h = page.bound().width, page.bound().height
            canvas_w, canvas_h = self.canvas.winfo_width(), self.canvas.winfo_height()
            
            if self.is_wide_screen():
                canvas_w /= 2 # Cada página ocupa la mitad del ancho
                
            scale_w = (canvas_w - 40) / page_w 
            scale_h = (canvas_h - 40) / page_h
            scale = min(scale_w, scale_h) * self.zoom_level
            
            mat = fitz.Matrix(scale, scale)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            return ImageTk.PhotoImage(img)
        except Exception as e:
            print(f"Error renderizando página {page_number}: {e}")
            return None

    def change_page(self, direction):
        """ Navega entre páginas. El 'paso' (step) es 1 o 2 dependiendo de la vista. """
        step = 2 if self.is_wide_screen() else 1
        new_page = self.current_page + (step * direction)
        
        if 0 <= new_page < self.total_pages:
            self.current_page = new_page
            self.display_current_view()
            self.update_controls_state()

    def zoom_in(self):
        self.zoom_level *= 1.2
        self.display_current_view()

    def zoom_out(self):
        if self.zoom_level > 0.3: # Evita que el zoom sea demasiado pequeño
            self.zoom_level /= 1.2
            self.display_current_view()

    # --- Funciones para Gestos Táctiles ---
    def start_swipe(self, event):
        """ Guarda la posición inicial del toque/clic. """
        self.swipe_start_x = event.x

    def perform_swipe(self, event):
        """ Calcula el deslizamiento y cambia de página si se supera el umbral. """
        if self.swipe_start_x == 0:
            return
        
        dx = event.x - self.swipe_start_x
        
        if dx > self.SWIPE_THRESHOLD: # Deslizar a la derecha
            self.change_page(-1) # Ir a la página anterior
            self.swipe_start_x = 0 # Reiniciar para evitar saltos múltiples
        elif dx < -self.SWIPE_THRESHOLD: # Deslizar a la izquierda
            self.change_page(1) # Ir a la página siguiente
            self.swipe_start_x = 0 # Reiniciar

    # --- Actualización de la UI ---
    def update_page_label(self):
        if not self.pdf_document:
            label = "Página: -/-"
        elif self.is_wide_screen():
            page1 = self.current_page + 1
            page2 = min(self.current_page + 2, self.total_pages)
            label = f"Páginas: {page1}-{page2} / {self.total_pages}"
        else:
            label = f"Página: {self.current_page + 1} / {self.total_pages}"
        self.page_label.config(text=label)

    def update_controls_state(self):
        has_doc = self.pdf_document is not None
        self.btn_zoom_in.config(state="normal" if has_doc else "disabled")
        self.btn_zoom_out.config(state="normal" if has_doc else "disabled")

if __name__ == "__main__":
    root = tk.Tk()
    app = ResponsivePDFViewer(root)
    root.mainloop()
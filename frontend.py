import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk
import backend
import sys
import os
import threading
import time
import logging
import subprocess
import gettext
from typing import Optional, Tuple

# Setup internationalization
_ = gettext.gettext

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('nesspresso_frontend.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Dark Theme Color Palette
COLORS = {
    'bg_primary': '#1a1a1a',
    'bg_secondary': '#2d2d2d',
    'bg_tertiary': '#3d3d3d',
    'bg_card': '#242424',
    'text_primary': '#ffffff',
    'text_secondary': '#cccccc',
    'text_muted': '#888888',
    'accent_primary': '#007acc',
    'accent_hover': '#0099ff',
    'success': '#28a745',
    'warning': '#ffc107',
    'error': '#dc3545',
    'border': '#404040',
    'shadow': '#0d1117'
}

class ProcessingState:
    """Thread-safe processing state management"""
    def __init__(self):
        self.lock = threading.Lock()
        self._done = False
        
    @property
    def done(self):
        with self.lock:
            return self._done
            
    @done.setter
    def done(self, value):
        with self.lock:
            self._done = value

class ToolTip:
    """Custom tooltip implementation"""
    def __init__(self, widget, text):
        # Handle DarkButton objects by accessing their actual button widget
        if hasattr(widget, 'button'):
            self.widget = widget.button
        else:
            self.widget = widget
        self.text = text
        self.tipwindow = None
        self.id = None
        self.x = self.y = 0
        self.widget.bind("<Enter>", self.showtip)
        self.widget.bind("<Leave>", self.hidetip)

    def showtip(self, event):
        """Display tooltip"""
        if self.tipwindow:
            return
            
        try:
            x, y, _, _ = self.widget.bbox("insert")
        except tk.TclError:
            # If bbox fails, use widget position
            x = y = 0
        x += self.widget.winfo_rootx() + 25
        y += self.widget.winfo_rooty() + 25
        
        self.tipwindow = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        
        label = tk.Label(tw, text=self.text, justify='left',
                       background=COLORS['bg_tertiary'], 
                       foreground=COLORS['text_primary'],
                       relief='solid', borderwidth=1,
                       font=("Segoe UI", 10))
        label.pack(ipadx=5, ipady=3)

    def hidetip(self, event=None):  # <-- Accept event argument
        """Hide tooltip"""
        if self.tipwindow:
            self.tipwindow.destroy()
            self.tipwindow = None

class LogoManager:
    """Handles logo loading and memory management"""
    def __init__(self):
        self._logo = None
        
    def load_logo(self, parent_frame) -> bool:
        """Load logo image with fallback to text"""
        try:
            logo_img = Image.open(resource_path('Banner.jpg')).resize(
                (200, 50), Image.Resampling.LANCZOS)
            self._logo = ImageTk.PhotoImage(logo_img)
            tk.Label(parent_frame, image=self._logo, 
                    bg=COLORS['bg_secondary']).pack()
            return True
        except Exception as e:
            logger.warning(f"Logo loading failed: {str(e)}")
            tk.Label(parent_frame, text="NESSPRESSO", 
                     font=("Segoe UI", 20, "bold"),
                     bg=COLORS['bg_secondary'], 
                     fg=COLORS['text_primary']).pack()
            return False

class ModernProgressBar:
    """Custom animated progress bar"""
    def __init__(self, parent, width=400, height=6):
        self.parent = parent
        self.width = width
        self.height = height
        self.progress = 0
        
        self.frame = tk.Frame(parent, bg=COLORS['bg_card'])
        self.bg_canvas = tk.Canvas(self.frame, width=width, height=height, 
                                 bg=COLORS['bg_tertiary'], highlightthickness=0)
        self.bg_canvas.pack()
        
        self.progress_canvas = tk.Canvas(self.frame, width=width, height=height,
                                       bg=COLORS['bg_tertiary'], highlightthickness=0)
        self.progress_canvas.place(x=0, y=0)
        self.progress_rect = self.progress_canvas.create_rectangle(
            0, 0, 0, height, fill=COLORS['accent_primary'], outline='')
        
    def set_progress(self, value):
        """Set progress percentage (0-100)"""
        self.progress = max(0, min(100, value))
        progress_width = (self.width * self.progress) / 100
        self.progress_canvas.coords(self.progress_rect, 0, 0, progress_width, self.height)
        
    def pack(self, **kwargs):
        self.frame.pack(**kwargs)
        
    def grid(self, **kwargs):
        self.frame.grid(**kwargs)
        
    def update(self):
        self.progress_canvas.update()

class DarkButton:
    """Styled button with hover effects"""
    def __init__(self, parent, text, command=None, width=200, height=45, font_size=12):
        self.parent = parent
        self.text = text
        self.command = command
        
        self.frame = tk.Frame(parent, bg=COLORS['bg_card'])
        self.button = tk.Button(
            self.frame, 
            text=text, 
            command=command,
            font=("Segoe UI", font_size, "bold"),
            bg=COLORS['accent_primary'], 
            fg=COLORS['text_primary'],
            activebackground=COLORS['accent_hover'], 
            activeforeground=COLORS['text_primary'],
            bd=0, 
            relief='flat', 
            cursor="hand2",
            width=max(1, int(width/10)), 
            height=max(1, int(height/25))
        )
        self.button.pack(fill=tk.BOTH, expand=True)
        self.button.bind("<Enter>", self.on_enter)
        self.button.bind("<Leave>", self.on_leave)
        
    def on_enter(self, event):
        self.button.config(bg=COLORS['accent_hover'])
        
    def on_leave(self, event):
        self.button.config(bg=COLORS['accent_primary'])
        
    def pack(self, **kwargs):
        self.frame.pack(**kwargs)
        
    def grid(self, **kwargs):
        self.frame.grid(**kwargs)

def resource_path(relative_path: str) -> str:
    """Get absolute path to resource, works for dev and for PyInstaller"""
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def center_window(root, width: int = 1200, height: int = 700) -> None:
    """Center window on screen"""
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    x = (screen_width // 2) - (width // 2)
    y = (screen_height // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')

def setup_styles() -> None:
    """Configure ttk styles for dark theme"""
    style = ttk.Style()
    style.theme_use('clam')
    
    style.configure('Dark.TCombobox',
                   fieldbackground=COLORS['bg_tertiary'],
                   background=COLORS['bg_secondary'],
                   foreground=COLORS['text_primary'],
                   borderwidth=1,
                   relief='flat')
    
    style.map('Dark.TCombobox',
              fieldbackground=[('readonly', COLORS['bg_tertiary'])],
              selectbackground=[('readonly', COLORS['accent_primary'])],
              selectforeground=[('readonly', COLORS['text_primary'])])

def validate_file_size(file_path: str, max_size_mb: int = 100) -> Tuple[bool, float]:
    """Validate file size doesn't exceed maximum"""
    try:
        file_size = os.path.getsize(file_path)
        max_size_bytes = max_size_mb * 1024 * 1024
        size_mb = file_size / (1024 * 1024)
        return file_size <= max_size_bytes, size_mb
    except Exception as e:
        logger.error(f"File size validation failed: {str(e)}")
        return False, 0

def validate_file_contents(file_path: str) -> bool:
    """Quick check if file looks like a Nessus report"""
    try:
        with open(file_path, 'rb') as f:
            header = f.read(500).decode('utf-8', errors='ignore')
            return all(col in header for col in ['Risk', 'Host', 'Name'])
    except Exception as e:
        logger.error(f"Content validation failed: {str(e)}")
        return False

def update_result_label(result_label: tk.Label, file_path: str) -> None:
    """Smart path display with ellipsis for long paths"""
    max_len = 60
    if len(file_path) > max_len:
        head = file_path[:20]
        tail = file_path[-30:]
        display_path = f"{head}...{tail}"
    else:
        display_path = file_path
        
    result_label.config(
        text=f"✓ {_('Report processed successfully!')}\n\n{display_path}",
        fg=COLORS['success']
    )

def show_about() -> None:
    """Show about dialog"""
    about_text = _("""Nesspresso - Nessus Report Converter
Version 2.1

A professional tool for converting Nessus vulnerability scan reports 
into comprehensive Excel reports.

© 2025 Info eShield Cyber Solutions
All rights reserved.

For support, contact: support@infoeshield.com""")
    messagebox.showinfo(_("About Nesspresso"), about_text)

def update_progress_bar(progress_var: tk.IntVar, 
                      progress_bar: ModernProgressBar, 
                      status_label: tk.Label,
                      state: ProcessingState) -> None:
    """Animate progress bar with status updates"""
    steps = [
        (10, _("Reading file...")),
        (25, _("Validating data...")),
        (40, _("Processing vulnerabilities...")),
        (60, _("Generating report...")),
        (80, _("Applying formatting...")),
        (95, _("Creating charts...")),
        (100, _("Complete!"))
    ]
    
    for progress, status in steps:
        if state.done:
            break
        progress_var.set(progress)
        progress_bar.set_progress(progress)
        status_label.config(text=status)
        progress_bar.update()
        time.sleep(0.5)

def upload_file(result_label: tk.Label, 
              progress_var: tk.IntVar, 
              progress_bar: ModernProgressBar, 
              report_type_var: tk.StringVar,
              state: ProcessingState) -> None:
    """Handle file upload and processing"""
    try:
        file_path = filedialog.askopenfilename(
            title=_("Select Nessus Report"),
            filetypes=[
                (_("CSV files"), "*.csv"), 
                (_("Excel files"), "*.xlsx;*.xls"), 
                (_("All files"), "*.*")
            ]
        )
        
        if not file_path:
            return
            
        # Security: Normalize and verify path
        file_path = os.path.abspath(os.path.normpath(file_path))
        if not os.path.exists(file_path):
            raise ValueError(_("Selected file does not exist"))
        
        # Validate file
        is_valid_size, size_mb = validate_file_size(file_path)
        if not is_valid_size:
            raise ValueError(_("File size {:.1f}MB exceeds 100MB limit").format(size_mb))
            
        file_ext = os.path.splitext(file_path)[1].lower()
        if file_ext not in ['.csv', '.xlsx', '.xls']:
            raise ValueError(_("Unsupported file type: {}").format(file_ext))
            
        if not validate_file_contents(file_path):
            raise ValueError(_("File doesn't appear to be a Nessus report"))
            
        messagebox.showinfo(
            _("File Uploaded"), 
            _("File uploaded successfully!\nSize: {:.1f} MB").format(size_mb)
        )
        
        # Reset UI state
        state.done = False
        progress_var.set(0)
        progress_bar.set_progress(0)
        result_label.config(
            text=_("Processing your file, please wait..."), 
            fg=COLORS['text_secondary']
        )
        
        # Start processing
        threading.Thread(
            target=process_file_background,
            args=(file_path, report_type_var.get(), 
                 result_label, progress_var, 
                 progress_bar, state),
            daemon=True
        ).start()
        
    except Exception as e:
        logger.exception("File upload failed")
        messagebox.showerror(
            _("Error"), 
            _("Failed to process file: {}").format(str(e))
        )
        state.done = True
        progress_var.set(0)
        progress_bar.set_progress(0)

def process_file_background(file_path: str, 
                          report_type: str,
                          result_label: tk.Label,
                          progress_var: tk.IntVar,
                          progress_bar: ModernProgressBar,
                          state: ProcessingState) -> None:
    """Background task for file processing"""
    try:
        # Start progress animation
        threading.Thread(
            target=update_progress_bar,
            args=(progress_var, progress_bar, result_label, state),
            daemon=True
        ).start()
        
        # Process file
        processed_file_path = backend.main(file_path, report_type)
        
        # Update UI
        state.done = True
        progress_var.set(100)
        progress_bar.set_progress(100)
        
        if processed_file_path:
            update_result_label(result_label, processed_file_path)
            logger.info(f"File processed: {processed_file_path}")
        else:
            result_label.config(
                text=_("✗ Processing failed. Check log for details."),
                fg=COLORS['error']
            )
            
    except Exception as e:
        logger.exception("Background processing failed")
        state.done = True
        progress_var.set(0)
        progress_bar.set_progress(0)
        result_label.config(
            text=_("✗ Error: {}").format(str(e)),
            fg=COLORS['error']
        )

def adjust_wraplength(event, content_frame: tk.Frame, 
                     result_label: tk.Label) -> None:
    """Adjust label wraplength on window resize"""
    frame_width = content_frame.winfo_width()
    if frame_width > 1:
        result_label.config(wraplength=frame_width - 40)

def main() -> None:
    """Main application entry point"""
    logger.info("Starting Nesspresso application")
    
    # Create main window
    root = tk.Tk()
    root.title(_("Nesspresso - Nessus Report Converter v2.1"))
    root.configure(bg=COLORS['bg_primary'])
    center_window(root)
    root.minsize(900, 600)
    
    # Setup styles and state
    setup_styles()
    processing_state = ProcessingState()
    
    # Try to set icon
    try:
        root.iconbitmap(resource_path('ies_ico1.ico'))
    except Exception as e:
        logger.warning(f"Could not load icon: {str(e)}")

    # Create menu bar
    menubar = tk.Menu(root, bg=COLORS['bg_secondary'], 
                     fg=COLORS['text_primary'])
    root.config(menu=menubar)
    
    # Help menu
    help_menu = tk.Menu(menubar, tearoff=0, 
                       bg=COLORS['bg_secondary'], 
                       fg=COLORS['text_primary'])
    menubar.add_cascade(label=_("Help"), menu=help_menu)
    help_menu.add_command(label=_("About"), command=show_about)

    # Header Frame
    header_frame = tk.Frame(root, bg=COLORS['bg_secondary'], height=80)
    header_frame.pack(fill=tk.X, side=tk.TOP)
    header_frame.pack_propagate(False)

    # Logo
    logo_frame = tk.Frame(header_frame, bg=COLORS['bg_secondary'])
    logo_frame.pack(side=tk.LEFT, padx=30, pady=15)
    LogoManager().load_logo(logo_frame)

    # Main content
    main_container = tk.Frame(root, bg=COLORS['bg_primary'])
    main_container.pack(fill=tk.BOTH, expand=True, padx=40, pady=30)

    content_frame = tk.Frame(main_container, bg=COLORS['bg_card'], 
                           relief='flat', bd=1)
    content_frame.pack(fill=tk.BOTH, expand=True)
    content_frame.grid_columnconfigure(0, weight=1)
    content_frame.grid_rowconfigure(7, weight=1)

    # UI Elements
    title_label = tk.Label(
        content_frame, 
        text=_("Upload Your Nessus Report"),
        font=("Segoe UI", 24, "bold"),
        bg=COLORS['bg_card'], fg=COLORS['text_primary']
    )
    title_label.grid(row=0, column=0, pady=(40, 10), sticky="n")

    subtitle_label = tk.Label(
        content_frame,
        text=_("Convert your vulnerability scan results into comprehensive reports"),
        font=("Segoe UI", 12),
        bg=COLORS['bg_card'], fg=COLORS['text_secondary']
    )
    subtitle_label.grid(row=1, column=0, pady=(0, 30), sticky="n")

    # Report type selection
    type_frame = tk.Frame(content_frame, bg=COLORS['bg_card'])
    type_frame.grid(row=2, column=0, pady=20, sticky="n")

    type_label = tk.Label(
        type_frame, 
        text=_("Select Report Type:"), 
        font=("Segoe UI", 14, "bold"),
        bg=COLORS['bg_card'], fg=COLORS['text_primary']
    )
    type_label.pack(pady=(0, 10))

    report_type_var = tk.StringVar()
    report_type_menu = ttk.Combobox(
        type_frame, 
        textvariable=report_type_var,
        font=("Segoe UI", 12), 
        state="readonly",
        width=35, 
        style='Dark.TCombobox'
    )
    report_type_menu['values'] = [
        _("Open Status Report"), 
        _("Closed Status Report")
    ]
    report_type_menu.current(0)
    report_type_menu.pack(pady=5)

    # Progress bar
    progress_var = tk.IntVar()
    progress_bar = ModernProgressBar(content_frame, width=400, height=6)
    progress_bar.grid(row=5, column=0, pady=20, sticky="n")

    # Result label
    result_label = tk.Label(
        content_frame, 
        text="", 
        font=("Segoe UI", 12),
        bg=COLORS['bg_card'], 
        fg=COLORS['text_secondary'],
        wraplength=600, 
        justify="center"
    )
    result_label.grid(row=6, column=0, pady=20, sticky="n")

    # Upload button (moved after result_label to fix scope issue)
    upload_button = DarkButton(
        content_frame, 
        _("Choose File"),
        lambda: upload_file(
            result_label, 
            progress_var, 
            progress_bar, 
            report_type_var,
            processing_state
        ),
        width=200, 
        height=50, 
        font_size=14
    )
    upload_button.grid(row=3, column=0, pady=30, sticky="n")
    
    # Add tooltip to upload button
    ToolTip(upload_button, _("Select Nessus CSV or Excel file"))

    # Info label
    info_label = tk.Label(
        content_frame,
        text=_("Supported formats: CSV, XLSX, XLS | Max size: 100MB"),
        font=("Segoe UI", 11),
        bg=COLORS['bg_card'], fg=COLORS['text_muted']
    )
    info_label.grid(row=4, column=0, pady=(0, 20), sticky="n")

    # Footer
    footer_frame = tk.Frame(root, bg=COLORS['bg_secondary'], height=50)
    footer_frame.pack(fill=tk.X, side=tk.BOTTOM)
    footer_frame.pack_propagate(False)

    footer_label = tk.Label(
        footer_frame,
        text=_("© 2025 Info eShield Cyber Solutions. All rights reserved."),
        font=("Segoe UI", 10),
        bg=COLORS['bg_secondary'], fg=COLORS['text_muted']
    )
    footer_label.pack(pady=15)

    # Bindings
    content_frame.bind(
        "<Configure>", 
        lambda e: adjust_wraplength(e, content_frame, result_label)
    )

    def on_closing():
        """Handle window close"""
        processing_state.done = True
        logger.info("Application closing")
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)
    logger.info("UI initialized successfully")
    root.mainloop()

if __name__ == "__main__":
    main()
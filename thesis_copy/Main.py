import sys
from pathlib import Path
from tkinter import messagebox
from mysql.connector import Error as MySQLError
from frontend.app import Application
from frontend.components.feedback import connect_desktop_feedback
from backend.server import Peer


def main():
    app = Application()
    connect_desktop_feedback(app)
    app.protocol("WM_DELETE_WINDOW", app.quit)
    peer = None
    try:
        peer = Peer()
        peer.start_server()
        app.mainloop()
    except MySQLError as error:
        messagebox.showerror(
            "MySQL startup error",
            f"{error.msg}\n\nCheck the MySQL server and the [database] settings in config.ini.",
            parent=app,
        )
    except (OSError, RuntimeError) as error:
        messagebox.showerror("Backend startup error", str(error), parent=app)
    finally:
        try:
            if peer is not None:
                peer.shutdown_server()
        finally:
            app.destroy()


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in {"--provision-local-database", "--remove-local-service"}:
        from frontend.components.setup_dialogs import run_setup_mode
        sys.exit(run_setup_mode(sys.argv[1], Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent))
    main()

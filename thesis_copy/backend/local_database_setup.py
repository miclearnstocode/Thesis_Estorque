"""Provision the separately installed local MariaDB instance on Windows."""

from configparser import ConfigParser
import ctypes
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

import mysql.connector
import psutil

from backend.services.auth_service import hash_password
from backend.data.database import DatabaseInitializer


SERVICE = "CapSUComputerStudiesMariaDB"
DB_NAME = "deparment"
APP_USER = "computer_studies_app"
HOST = "127.0.0.1"


def program_data_dir():
    return Path(os.environ["ProgramData"]) / "CapSU" / "Computer Studies"


def run_command(arguments):
    # PyInstaller changes the DLL search path for its own libraries. The MariaDB
    # server and Windows tools need their native dependency search instead.
    kernel = ctypes.windll.kernel32
    if getattr(sys, "frozen", False):
        kernel.SetDllDirectoryW(None)
    try:
        return subprocess.run(
            [str(argument) for argument in arguments], capture_output=True, timeout=100,
            creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )
    finally:
        if getattr(sys, "frozen", False):
            kernel.SetDllDirectoryW(sys._MEIPASS)


def command(arguments, description):
    result = run_command(arguments)
    if result.returncode:
        raise RuntimeError(f"{description} failed (Windows exit code {result.returncode}).")


def state_path(base):
    return base / "provisioning.json"


def choose_port():
    with socket.socket() as reservation:
        reservation.bind((HOST, 0))
        return reservation.getsockname()[1]


def write_database_config(path, settings):
    config = ConfigParser(interpolation=None)
    config["database"] = {key: str(value) for key, value in settings.items()}
    config["deployment"] = {"mode": "managed-local"}
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        config.write(stream)
    temporary.replace(path)


def wait_for_database(settings, timeout=35):
    deadline = time.monotonic() + timeout
    while True:
        try:
            mysql.connector.connect(**settings, connection_timeout=2, use_pure=True).close()
            return
        except mysql.connector.Error as error:
            if time.monotonic() >= deadline:
                raise RuntimeError("The local MariaDB service did not become ready. Check its error log.") from error
            time.sleep(0.4)


def initialize_application(root_settings, app_password, manager=None):
    DatabaseInitializer({**root_settings, "database": DB_NAME}).create_database_and_tables(refresh_objects=True)
    with mysql.connector.connect(**root_settings, database=DB_NAME, use_pure=True) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM admin_management WHERE LOWER(role) = 'admin' AND is_active = 1")
        if not cursor.fetchone()[0]:
            if manager is None:
                raise ValueError("The first installation requires an administrator account.")
            email, password = manager()
            digest, salt = hash_password(password)
            cursor.execute(
                """
                INSERT INTO admin_management
                    (username, email, password, salt, role, is_active, last_login, registration_date)
                VALUES ('Administrator', %s, %s, %s, 'admin', 1, NOW(), NOW())
                """, (email, digest, salt),
            )
        cursor.execute("INSERT IGNORE INTO deans_list_criteria (school_year) VALUES ('DEFAULT')")
        connection.commit()
        for hostname in ("127.0.0.1", "localhost"):
            account = f"'{APP_USER}'@'{hostname}'"
            cursor.execute(f"CREATE USER IF NOT EXISTS {account} IDENTIFIED BY %s", (app_password,))
            cursor.execute(f"ALTER USER {account} IDENTIFIED BY %s", (app_password,))
            cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON `{DB_NAME}`.* TO {account}")


def service_status():
    try:
        return psutil.win_service_get(SERVICE).status()
    except psutil.NoSuchProcess:
        return None


def provision_local_database(app_dir, manager):
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError("Run setup as an administrator to install the local database service.")
    base = program_data_dir()
    base.mkdir(parents=True, exist_ok=True)
    command([
        "icacls.exe", base, "/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F",
        "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-19:(OI)(CI)M",
    ], "Protecting the database directory")
    runtime = app_dir / "mariadb"
    data = base / "Data"
    state_file = state_path(base)
    if not state_file.exists():
        if service_status() is not None or data.exists():
            raise RuntimeError("An unrecognized database installation already uses this service or data directory.")
        state_file.write_text(json.dumps({
            "port": choose_port(), "root_password": secrets.token_hex(32), "app_password": secrets.token_hex(32),
        }), encoding="utf-8")
    state = json.loads(state_file.read_text(encoding="utf-8"))
    options = data / "my.ini"
    server = runtime / "bin" / "mariadbd.exe"
    if not (data / "mysql").is_dir():
        initializer = runtime / "bin" / "mariadb-install-db.exe"
        command([
            initializer, f"--datadir={data}", f"--password={state['root_password']}",
            f"--port={state['port']}",
        ], "Initializing MariaDB")

    if service_status() is None:
        options.write_text(
            "[mysqld]\n"
            f'basedir="{runtime.as_posix()}"\n'
            f'datadir="{data.as_posix()}"\n'
            f"port={state['port']}\n"
            "bind-address=127.0.0.1\n"
            "local-infile=0\n"
            "log-error=computer-studies-mariadb.log\n",
            encoding="utf-8",
        )
        command([server, "--install", SERVICE, f"--defaults-file={options}"], "Registering the MariaDB service")
    command(["sc.exe", "config", SERVICE, "start=", "auto", "obj=", r"NT AUTHORITY\LocalService"], "Configuring the MariaDB service")
    if service_status() == "stopped":
        command(["sc.exe", "start", SERVICE], "Starting the MariaDB service")
    root_settings = {"host": HOST, "port": state["port"], "user": "root", "password": state["root_password"]}
    wait_for_database(root_settings)
    initialize_application(root_settings, state["app_password"], manager)
    app_settings = {
        "host": HOST, "port": state["port"], "user": APP_USER,
        "password": state["app_password"], "database": DB_NAME,
    }
    wait_for_database(app_settings, timeout=5)
    write_database_config(app_dir / "config.ini", app_settings)


def remove_local_service():
    if not state_path(program_data_dir()).exists() or service_status() is None:
        return
    status = service_status()
    if status == "running":
        command(["sc.exe", "stop", SERVICE], "Stopping the MariaDB service")
    deadline = time.monotonic() + 25
    while service_status() not in {None, "stopped"}:
        if time.monotonic() >= deadline:
            raise RuntimeError("The database service could not be stopped.")
        time.sleep(0.4)
    command(["sc.exe", "delete", SERVICE], "Removing the MariaDB service registration")

import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime
import io

# ----------------------------------------------------
# CONFIGURACIÓN GENERAL
# ----------------------------------------------------
st.set_page_config(page_title="Sistema de Inventario de Máquinas", layout="wide")
st.title("🖨️ Sistema de Inventario de Máquinas")

DB_NAME = "inventario.db"

# ----------------------------------------------------
# CONEXIÓN Y CREACIÓN DE BASE DE DATOS
# ----------------------------------------------------
def get_conn():
    return sqlite3.connect(DB_NAME, check_same_thread=False)

def init_db():
    conn = get_conn()
    cur = conn.cursor()

    # Tabla usuarios
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    """)

    # Tabla máquinas
    cur.execute("""
        CREATE TABLE IF NOT EXISTS maquinas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entidad TEXT,
            area TEXT,
            marca TEXT,
            modelo TEXT,
            serie TEXT,
            ip TEXT,
            condiciones TEXT,
            contador INTEGER,
            tipo_maquina TEXT,
            fecha_registro TEXT,
            usuario_registro TEXT
        )
    """)

    conn.commit()

    # Crear usuarios si no existen
    cur.execute("SELECT COUNT(*) FROM users")
    count = cur.fetchone()[0]

    if count == 0:
        # ADMIN
        cur.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                    ("copiermaster", "master2026", "admin"))

        # TÉCNICOS
        tecnicos = [
            ("alexloor", "loor2026"),
            ("bryanronquillo", "ronquillo2026"),
            ("brayanrodriguez", "rodriguez2026"),
            ("alfredotenecora", "tenecora2026"),
            ("jecsermera", "mera2026"),
            ("diogomera", "mera2026"),
        ]

        for u, p in tecnicos:
            cur.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                        (u, p, "tecnico"))

        conn.commit()

    conn.close()


# ----------------------------------------------------
# LOGIN
# ----------------------------------------------------
def validar_usuario(username, password):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT username, role FROM users WHERE username=? AND password=?", (username, password))
    row = cur.fetchone()
    conn.close()
    if row:
        return {"username": row[0], "role": row[1]}
    return None


# ----------------------------------------------------
# IDENTIFICACIÓN DE COLUMNAS
# ----------------------------------------------------
def detectar_columna(df, opciones):
    for op in opciones:
        if op in df.columns:
            return op
    return None


# ----------------------------------------------------
# CLASIFICACIÓN DE MÁQUINA
# ----------------------------------------------------
def clasificar_maquina(marca, modelo):
    marca = str(marca).upper()
    modelo = str(modelo).upper()

    # --- RICOH ---
    if "RICOH" in marca:
        if "MPC" in modelo:
            return "Ricoh MPC (Color)"
        if "IMC" in modelo:
            return "Ricoh IMC (Color)"
        if "IM" in modelo:
            return "Ricoh IM"
        if "MP" in modelo:
            return "Ricoh MP"
        return "Ricoh (Otro)"

    # --- KYOCERA ---
    if "KYOCERA" in marca:
        if any(x in modelo for x in ["C", "M", "Y", "COLOR"]):
            return "Kyocera Color"
        return "Kyocera Blanco y Negro"

    # --- KONICA ---
    if "KONICA" in marca:
        if any(x in modelo for x in ["C", "M", "Y"]):
            return "Konica Minolta Color"
        return "Konica Minolta B/N"

    return "Otra Marca"


# ----------------------------------------------------
# IMPORTAR EXCEL A BASE DE DATOS
# ----------------------------------------------------
def importar_excel_a_bd(archivo, usuario):
    df = pd.read_excel(archivo)
    df.columns = [c.strip() for c in df.columns]

    # Detectar columnas
    col_marca = detectar_columna(df, ["MARCA", "IMPRESORA"])
    col_modelo = detectar_columna(df, ["MODELO", "IMPRESORA 2"])
    col_entidad = detectar_columna(df, ["ENTIDAD"])
    col_area = detectar_columna(df, ["ÁREA O DEPARTAMENTO", "AREA"])
    col_serie = detectar_columna(df, ["SERIE"])
    col_ip = detectar_columna(df, ["IP DEL EQUIPO", "IP"])
    col_cond = detectar_columna(df, ["CONDICIONES DEL EQUIPO", "Condiciones del equipo"])
    col_cont = detectar_columna(df, ["CONTADOR", "LECTURA", "IMPRESIONES"])

    if col_marca is None:
        st.error("❌ ARCHIVO NO VÁLIDO: Falta columna de MARCA / IMPRESORA.")
        return

    df["TIPO"] = df.apply(lambda r: clasificar_maquina(r[col_marca],
                                                       r[col_modelo] if col_modelo else ""), axis=1)

    conn = get_conn()
    cur = conn.cursor()

    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for _, r in df.iterrows():
        cur.execute("""
        INSERT INTO maquinas (entidad, area, marca, modelo, serie, ip, condiciones, contador,
                              tipo_maquina, fecha_registro, usuario_registro)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            r[col_entidad] if col_entidad else None,
            r[col_area] if col_area else None,
            r[col_marca],
            r[col_modelo] if col_modelo else None,
            r[col_serie] if col_serie else None,
            r[col_ip] if col_ip else None,
            r[col_cond] if col_cond else None,
            int(r[col_cont]) if col_cont and not pd.isna(r[col_cont]) else None,
            r["TIPO"],
            fecha,
            usuario
        ))

    conn.commit()
    conn.close()
    st.success("✅ Datos importados correctamente a la base.")


# ----------------------------------------------------
# INICIALIZAR BD
# ----------------------------------------------------
init_db()

# ----------------------------------------------------
# SI NO HAY LOGIN → MOSTRAR FORM
# ----------------------------------------------------
if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.user is None:
    st.subheader("🔐 Acceso al sistema")

    with st.form("login"):
        u = st.text_input("Usuario")
        p = st.text_input("Contraseña", type="password")
        ok = st.form_submit_button("Ingresar")

    if ok:
        user = validar_usuario(u, p)
        if user:
            st.session_state.user = user
            st.success(f"Bienvenido, {user['username']} ({user['role']})")
            st.experimental_rerun()
        else:
            st.error("Usuario o contraseña incorrectos.")

else:
    user = st.session_state.user
    st.info(f"👤 Sesión iniciada: {user['username']} | Rol: {user['role']}")

    if st.button("Cerrar sesión"):
        st.session_state.user = None
        st.experimental_rerun()

    # ------------------------------------------------
    # MENÚ PRINCIPAL
    # ------------------------------------------------
    menu = st.sidebar.radio("Menú", ["Inventario", "Importar Excel", "Editar equipo", "Reportes"])

    # ------------------------------------------------
    # 1) INVENTARIO
    # ------------------------------------------------
    if menu == "Inventario":
        st.subheader("📋 Inventario General")

        conn = get_conn()
        df = pd.read_sql_query("SELECT * FROM maquinas", conn)
        conn.close()

        if df.empty:
            st.warning("No hay datos en inventario.")
        else:
            entidades = ["Todas"] + sorted(df["entidad"].dropna().unique().tolist())
            tipos = ["Todos"] + sorted(df["tipo_maquina"].dropna().unique().tolist())

            e_sel = st.selectbox("Entidad", entidades)
            t_sel = st.selectbox("Tipo de máquina", tipos)

            df_f = df.copy()
            if e_sel != "Todas":
                df_f = df_f[df_f["entidad"] == e_sel]
            if t_sel != "Todos":
                df_f = df_f[df_f["tipo_maquina"] == t_sel]

            st.write("Máquinas encontradas:", len(df_f))

            # Resumen
            st.subheader("📌 Resumen")
            resumen = df_f["tipo_maquina"].value_counts().reset_index()
            resumen.columns = ["Tipo de máquina", "Cantidad"]
            st.table(resumen)

            st.subheader("📄 Detalle")
            st.dataframe(df_f, use_container_width=True)

    # ------------------------------------------------
    # 2) IMPORTAR EXCEL (solo admin)
    # ------------------------------------------------
    elif menu == "Importar Excel":
        if user["role"] != "admin":
            st.error("Solo el administrador puede importar datos.")
        else:
            st.subheader("📥 Importar Excel a base de datos")

            archivo = st.file_uploader("Selecciona archivo .xlsx", type=["xlsx"])

            if archivo and st.button("Importar"):
                importar_excel_a_bd(archivo, user["username"])

    # ------------------------------------------------
    # 3) EDITAR EQUIPO (roles: admin y tecnico)
    # ------------------------------------------------
    elif menu == "Editar equipo":
        st.subheader("🛠 Editar máquina")

        conn = get_conn()
        df = pd.read_sql_query("SELECT * FROM maquinas", conn)
        conn.close()

        if df.empty:
            st.warning("No hay máquinas.")
        else:
            lista = df.apply(lambda r: f"{r['id']} - {r['marca']} {r['modelo']} ({r['serie']})", axis=1)
            sel = st.selectbox("Seleccione una máquina", lista)
            id_sel = int(sel.split(" - ")[0])

            conn = get_conn()
            cur = conn.cursor()
            cur.execute("SELECT * FROM maquinas WHERE id=?", (id_sel,))
            row = cur.fetchone()
            conn.close()

            if row:
                (id_m, entidad, area, marca, modelo, serie, ip, cond, cont, tipo, fecha, usuario_reg) = row

                with st.form("editar"):
                    entidad_n = st.text_input("Entidad", entidad or "")
                    area_n = st.text_input("Área", area or "")
                    marca_n = st.text_input("Marca", marca or "")
                    modelo_n = st.text_input("Modelo", modelo or "")
                    serie_n = st.text_input("Serie", serie or "")
                    ip_n = st.text_input("IP", ip or "")
                    cond_n = st.text_input("Condiciones", cond or "")
                    cont_n = st.number_input("Contador", value=cont if cont else 0)

                    g = st.form_submit_button("Guardar cambios")

                if g:
                    nuevo_tipo = clasificar_maquina(marca_n, modelo_n)

                    conn = get_conn()
                    cur = conn.cursor()
                    cur.execute("""
                    UPDATE maquinas
                    SET entidad=?, area=?, marca=?, modelo=?, serie=?, ip=?,
                        condiciones=?, contador=?, tipo_maquina=?
                    WHERE id=?
                    """, (entidad_n, area_n, marca_n, modelo_n, serie_n, ip_n,
                          cond_n, int(cont_n), nuevo_tipo, id_m))

                    conn.commit()
                    conn.close()
                    st.success("✅ Datos actualizados.")

    # ------------------------------------------------
    # 4) REPORTES
    # ------------------------------------------------
    elif menu == "Reportes":
        st.subheader("📊 Reportes por entidad")

        conn = get_conn()
        df = pd.read_sql_query("SELECT * FROM maquinas", conn)
        conn.close()

        if df.empty:
            st.warning("No hay datos.")
        else:
            entidades = ["Todas"] + sorted(df["entidad"].dropna().unique().tolist())
            e_sel = st.selectbox("Entidad", entidades)

            df_r = df.copy()
            if e_sel != "Todas":
                df_r = df_r[df_r["entidad"] == e_sel]

            st.write("Registros:", len(df_r))
            st.dataframe(df_r, use_container_width=True)

            # Exportar
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
                df_r.to_excel(writer, index=False, sheet_name="Reporte")

            st.download_button(
                "⬇️ Descargar Excel",
                buffer.getvalue(),
                f"Reporte_{e_sel}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

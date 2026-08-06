import flet as ft
import yt_dlp
import threading
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog
import re  # ✅ NUEVO: Para detectar playlists

# ================== VARIABLES GLOBALES ==================

calidad_seleccionada = "Máxima"
modo_seleccionado = "Video+Audio"
descarga_activa = False
evento_cancelar = threading.Event()

# ================== FUNCIONES AUXILIARES ==================

def es_playlist(url):
    """Detecta si una URL es de una playlist de YouTube"""
    patrones = [
        r'youtube\.com/playlist\?list=',
        r'youtube\.com/watch\?v=.+&list=',
        r'youtu\.be/.+\?list=',
    ]
    for patron in patrones:
        if re.search(patron, url):
            return True
    return False

def obtener_videos_playlist(url):
    """Obtiene las URLs de todos los videos de una playlist"""
    ydl_opts = {
        'quiet': True,
        'extract_flat': True,  # ✅ Solo extraer info, no descargar
        'ignoreerrors': True,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if 'entries' in info:
                # Es una playlist
                urls = []
                for entry in info['entries']:
                    if entry:
                        urls.append(f"https://www.youtube.com/watch?v={entry['id']}")
                return urls
            else:
                # Es un solo video
                return [url]
    except Exception as e:
        print(f"Error al obtener playlist: {e}")
        return [url]

# ================== FUNCIONES DE DESCARGA ==================

def seleccionar_carpeta():
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    carpeta = filedialog.askdirectory(title="Selecciona dónde guardar el archivo")
    root.destroy()
    return carpeta

def descargar_simple(url, carpeta, calidad, modo, nombre_personalizado, 
                     barra, estado_label, tamaño_label, velocidad_label, tiempo_label, 
                     btn_descargar, btn_cancelar, page):
    
    global descarga_activa
    descarga_activa = True
    evento_cancelar.clear()
    
    try:
        if nombre_personalizado:
            nombre_archivo = nombre_personalizado
        else:
            nombre_archivo = '%(title)s'
        
        if modo == "Solo audio":
            ydl_opts = {
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '320',
                }],
                'outtmpl': os.path.join(carpeta, f'{nombre_archivo}.%(ext)s'),
                'quiet': True,
                'continuedl': True,
                'ignoreerrors': True,
            }
        else:
            ydl_opts = {
                'format': 'bestvideo+bestaudio/best',
                'merge_output_format': 'mp4',
                'outtmpl': os.path.join(carpeta, f'{nombre_archivo}.%(ext)s'),
                'quiet': True,
                'continuedl': True,
                'ignoreerrors': True,
            }
        
        def hook_progreso(d):
            if evento_cancelar.is_set():
                raise Exception("Descarga cancelada por el usuario")
                
            if d['status'] == 'downloading':
                if 'total_bytes' in d and d['total_bytes'] > 0:
                    total = d['total_bytes']
                    descargado = d['downloaded_bytes']
                    porcentaje = min(100, (descargado / total) * 100)
                    barra.value = porcentaje / 100
                    estado_label.value = f"⏳ {porcentaje:.1f}%"
                    
                    if total > 1024 * 1024:
                        total_texto = f"{total / 1024 / 1024:.1f} MB"
                        descargado_texto = f"{descargado / 1024 / 1024:.1f} MB"
                    else:
                        total_texto = f"{total / 1024:.1f} KB"
                        descargado_texto = f"{descargado / 1024:.1f} KB"
                    tamaño_label.value = f"📦 {descargado_texto} / {total_texto}"
                    
                    if 'speed' in d and d['speed']:
                        velocidad = d['speed']
                        if velocidad > 1024 * 1024:
                            velocidad_texto = f"🚀 {velocidad / 1024 / 1024:.1f} MB/s"
                        else:
                            velocidad_texto = f"🚀 {velocidad / 1024:.1f} KB/s"
                        velocidad_label.value = velocidad_texto
                    
                    if 'eta' in d and d['eta']:
                        eta = d['eta']
                        if eta > 60:
                            minutos = eta // 60
                            segundos = eta % 60
                            tiempo_texto = f"⏱️ {minutos}m {segundos}s"
                        else:
                            tiempo_texto = f"⏱️ {eta}s"
                        tiempo_label.value = tiempo_texto
                    
                    page.update()
                    
            elif d['status'] == 'finished':
                barra.value = 1.0
                estado_label.value = "✅ ¡Completado!"
                tamaño_label.value = "✅ Archivo descargado"
                velocidad_label.value = ""
                tiempo_label.value = "✅ Completado"
                page.update()
        
        ydl_opts['progress_hooks'] = [hook_progreso]
        
        estado_label.value = "⏳ Conectando..."
        page.update()
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        descarga_activa = False
        btn_descargar.disabled = False
        btn_cancelar.disabled = True
        page.update()
            
    except Exception as e:
        error_msg = str(e)
        if "cancelada" in error_msg.lower():
            estado_label.value = "⏹️ Cancelado"
        else:
            estado_label.value = f"❌ Error: {error_msg[:100]}"
        barra.value = 0
        descarga_activa = False
        btn_descargar.disabled = False
        btn_cancelar.disabled = True
        page.update()
        print(f"❌ Error: {error_msg}")

def descargar_multiples(urls, carpeta, calidad, modo, 
                        barra, estado_label, tamaño_label, velocidad_label, tiempo_label, 
                        btn_descargar, btn_cancelar, page):
    
    global descarga_activa
    descarga_activa = True
    evento_cancelar.clear()
    total_urls = len(urls)
    completadas = 0
    
    try:
        for i, url in enumerate(urls):
            if evento_cancelar.is_set():
                break
                
            url = url.strip()
            if not url:
                continue
            
            estado_label.value = f"⏳ Video {i+1} de {total_urls}..."
            page.update()
            
            if modo == "Solo audio":
                ydl_opts = {
                    'format': 'bestaudio/best',
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '320',
                    }],
                    'outtmpl': os.path.join(carpeta, '%(title)s.%(ext)s'),
                    'quiet': True,
                    'continuedl': True,
                    'ignoreerrors': True,
                }
            else:
                ydl_opts = {
                    'format': 'bestvideo+bestaudio/best',
                    'merge_output_format': 'mp4',
                    'outtmpl': os.path.join(carpeta, '%(title)s.%(ext)s'),
                    'quiet': True,
                    'continuedl': True,
                    'ignoreerrors': True,
                }
            
            def hook_progreso(d):
                if evento_cancelar.is_set():
                    raise Exception("Descarga cancelada por el usuario")
                    
                if d['status'] == 'downloading':
                    if 'total_bytes' in d and d['total_bytes'] > 0:
                        total = d['total_bytes']
                        descargado = d['downloaded_bytes']
                        porcentaje = min(100, (descargado / total) * 100)
                        barra.value = porcentaje / 100
                        estado_label.value = f"⏳ {i+1}/{total_urls} - {porcentaje:.1f}%"
                        
                        if total > 1024 * 1024:
                            total_texto = f"{total / 1024 / 1024:.1f} MB"
                            descargado_texto = f"{descargado / 1024 / 1024:.1f} MB"
                        else:
                            total_texto = f"{total / 1024:.1f} KB"
                            descargado_texto = f"{descargado / 1024:.1f} KB"
                        tamaño_label.value = f"📦 {descargado_texto} / {total_texto}"
                        
                        if 'speed' in d and d['speed']:
                            velocidad = d['speed']
                            if velocidad > 1024 * 1024:
                                velocidad_texto = f"🚀 {velocidad / 1024 / 1024:.1f} MB/s"
                            else:
                                velocidad_texto = f"🚀 {velocidad / 1024:.1f} KB/s"
                            velocidad_label.value = velocidad_texto
                        
                        if 'eta' in d and d['eta']:
                            eta = d['eta']
                            if eta > 60:
                                minutos = eta // 60
                                segundos = eta % 60
                                tiempo_texto = f"⏱️ {minutos}m {segundos}s"
                            else:
                                tiempo_texto = f"⏱️ {eta}s"
                            tiempo_label.value = tiempo_texto
                        
                        page.update()
                        
                elif d['status'] == 'finished':
                    nonlocal completadas
                    completadas += 1
                    barra.value = 1.0
                    estado_label.value = f"✅ {completadas}/{total_urls} completados"
                    page.update()
            
            ydl_opts['progress_hooks'] = [hook_progreso]
            
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
            except Exception as e:
                if "cancelada" in str(e).lower():
                    break
                print(f"Error en {url}: {e}")
                continue
            
        if not evento_cancelar.is_set():
            estado_label.value = f"✅ ¡{completadas} descargas completadas!"
            tamaño_label.value = "✅ Todos los archivos descargados"
            velocidad_label.value = ""
            tiempo_label.value = "✅ Completado"
            barra.value = 1.0
            
    except Exception as e:
        if "cancelada" not in str(e).lower():
            estado_label.value = f"❌ Error: {str(e)[:100]}"
            barra.value = 0
    finally:
        descarga_activa = False
        btn_descargar.disabled = False
        btn_cancelar.disabled = True
        page.update()

def cancelar_descarga(btn_descargar, btn_cancelar, estado_label, barra, page):
    global descarga_activa
    
    if not descarga_activa:
        return
    
    evento_cancelar.set()
    estado_label.value = "⏹️ Cancelando..."
    btn_cancelar.disabled = True
    page.update()
    
    try:
        import subprocess
        subprocess.run('taskkill /F /IM ffmpeg.exe', shell=True, capture_output=True)
    except:
        pass
    
    btn_descargar.disabled = False
    btn_cancelar.disabled = True
    page.update()

# ================== FUNCIÓN PRINCIPAL FLET ==================

def main(page: ft.Page):
    global calidad_seleccionada, modo_seleccionado, descarga_activa
    
    page.title = "YouTube Downloader Pro"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#0a0a0f"
    page.padding = 50
    page.scroll = ft.ScrollMode.AUTO
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    
    # ====== ELEMENTOS DE LA INTERFAZ ======
    
    titulo = ft.Text("🎬 YouTube Downloader Pro", size=32, weight=ft.FontWeight.BOLD)
    subtitulo = ft.Text("Descarga videos, música y playlists", size=16, color="#a0a0b8")
    
    url_input = ft.TextField(
        label="🔗 URL (video, playlist o varias por línea)",
        hint_text="Pega una URL de video, playlist o varias (una por línea)",
        multiline=True,
        min_lines=3,
        max_lines=6,
        width=600,
        border_color="#6c63ff",
        focused_border_color="#6c63ff",
        filled=True,
        fill_color="#1a1a2e"
    )
    
    nombre_input = ft.TextField(
        label="✏️ Nombre del archivo (opcional)",
        hint_text="Solo para descarga individual (playlists usan título original)",
        width=500,
        border_color="#6c63ff",
        focused_border_color="#6c63ff",
        filled=True,
        fill_color="#1a1a2e"
    )
    
    # Botones de calidad
    calidad_label = ft.Text("📊 Calidad", size=14, weight=ft.FontWeight.BOLD)
    
    botones_calidad = []
    calidades = ["Máxima", "4K", "1080p", "720p"]
    
    def cambiar_calidad(e, calidad, btn):
        global calidad_seleccionada
        if descarga_activa:
            return
        calidad_seleccionada = calidad
        for b in botones_calidad:
            b.bgcolor = "#1a1a2e"
            b.color = "#a0a0b8"
        btn.bgcolor = "#6c63ff"
        btn.color = "white"
        page.update()
    
    for i, calidad in enumerate(calidades):
        btn = ft.Button(
            calidad,
            bgcolor="#6c63ff" if i == 0 else "#1a1a2e",
            color="white" if i == 0 else "#a0a0b8",
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10))
        )
        btn.on_click = lambda e, c=calidad, b=btn: cambiar_calidad(e, c, b)
        botones_calidad.append(btn)
    
    fila_calidad = ft.Row(botones_calidad, spacing=10, alignment=ft.MainAxisAlignment.CENTER)
    
    # Botones de modo
    modo_label = ft.Text("🎵 Modo", size=14, weight=ft.FontWeight.BOLD)
    
    botones_modo = []
    modos = ["Video+Audio", "Solo audio"]
    
    def cambiar_modo(e, modo, btn):
        global modo_seleccionado
        if descarga_activa:
            return
        modo_seleccionado = modo
        for b in botones_modo:
            b.bgcolor = "#1a1a2e"
            b.color = "#a0a0b8"
        btn.bgcolor = "#6c63ff"
        btn.color = "white"
        page.update()
    
    for i, modo in enumerate(modos):
        btn = ft.Button(
            modo,
            bgcolor="#6c63ff" if i == 0 else "#1a1a2e",
            color="white" if i == 0 else "#a0a0b8",
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10))
        )
        btn.on_click = lambda e, m=modo, b=btn: cambiar_modo(e, m, b)
        botones_modo.append(btn)
    
    fila_modo = ft.Row(botones_modo, spacing=10, alignment=ft.MainAxisAlignment.CENTER)
    
    # Barra de progreso
    progreso_label = ft.Text("📈 Progreso", size=14, weight=ft.FontWeight.BOLD)
    barra = ft.ProgressBar(width=500, color="#6c63ff", bgcolor="#1a1a2e", value=0)
    
    # Información en tiempo real
    estado_label = ft.Text("✅ Listo", color="#00d4aa")
    tamaño_label = ft.Text("📦 0 MB / 0 MB", color="#a0a0b8")
    velocidad_label = ft.Text("🚀 0 MB/s", color="#a0a0b8")
    tiempo_label = ft.Text("⏱️ Calculando...", color="#a0a0b8")
    
    columna_info1 = ft.Column([estado_label, tamaño_label], spacing=5)
    columna_info2 = ft.Column([velocidad_label, tiempo_label], spacing=5)
    info_row = ft.Row([columna_info1, columna_info2], spacing=50, alignment=ft.MainAxisAlignment.CENTER)
    
    # ====== BOTONES ======
    
    def descargar_click(e):
        global descarga_activa
        
        if descarga_activa:
            return
        
        texto_urls = url_input.value.strip()
        if not texto_urls:
            estado_label.value = "❌ Pega al menos una URL"
            page.update()
            return
        
        # Separar URLs por líneas
        urls = [u.strip() for u in texto_urls.split('\n') if u.strip()]
        
        if not urls:
            estado_label.value = "❌ No hay URLs válidas"
            page.update()
            return
        
        # ✅ DETECTAR PLAYLISTS
        urls_finales = []
        for url in urls:
            if es_playlist(url):
                # Es una playlist - obtener todos los videos
                estado_label.value = f"📋 Analizando playlist..."
                page.update()
                videos = obtener_videos_playlist(url)
                urls_finales.extend(videos)
                estado_label.value = f"📋 Playlist detectada: {len(videos)} videos"
                page.update()
            else:
                urls_finales.append(url)
        
        if not urls_finales:
            estado_label.value = "❌ No se encontraron videos"
            page.update()
            return
        
        estado_label.value = "📁 Selecciona carpeta..."
        page.update()
        
        carpeta = seleccionar_carpeta()
        
        if not carpeta:
            estado_label.value = "❌ No seleccionaste carpeta"
            page.update()
            return
        
        Path(carpeta).mkdir(parents=True, exist_ok=True)
        
        barra.value = 0
        estado_label.value = f"⏳ Iniciando descarga de {len(urls_finales)} video(s)..."
        tamaño_label.value = "📦 Obteniendo tamaño..."
        velocidad_label.value = "⏳ Analizando..."
        tiempo_label.value = "⏱️ Calculando..."
        btn_descargar.disabled = True
        btn_cancelar.disabled = False
        page.update()
        
        def tarea():
            try:
                if len(urls_finales) == 1:
                    nombre = nombre_input.value.strip() if nombre_input.value.strip() else ""
                    descargar_simple(
                        urls_finales[0], carpeta, calidad_seleccionada, modo_seleccionado,
                        nombre,
                        barra, estado_label, tamaño_label, velocidad_label, tiempo_label,
                        btn_descargar, btn_cancelar, page
                    )
                else:
                    descargar_multiples(
                        urls_finales, carpeta, calidad_seleccionada, modo_seleccionado,
                        barra, estado_label, tamaño_label, velocidad_label, tiempo_label,
                        btn_descargar, btn_cancelar, page
                    )
            except Exception as e:
                print(f"Error en hilo: {e}")
                estado_label.value = f"❌ Error: {str(e)[:100]}"
                btn_descargar.disabled = False
                btn_cancelar.disabled = True
                page.update()
        
        thread = threading.Thread(target=tarea, daemon=True)
        thread.start()
    
    btn_descargar = ft.Button(
        "⬇️ Descargar",
        bgcolor="#6c63ff",
        color="white",
        on_click=descargar_click,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12))
    )
    
    def cancelar_click(e):
        cancelar_descarga(btn_descargar, btn_cancelar, estado_label, barra, page)
    
    btn_cancelar = ft.Button(
        "❌ Cancelar",
        bgcolor="#ff6b6b",
        color="white",
        on_click=cancelar_click,
        disabled=True,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12))
    )
    
    botones_accion = ft.Row([
        btn_descargar,
        btn_cancelar,
    ], spacing=10, alignment=ft.MainAxisAlignment.CENTER)
    
    footer = ft.Text("🔹 YouTube Downloader Pro 2026 • Hecho con ❤️", size=12, color="#a0a0b8")
    
    page.add(
        titulo,
        subtitulo,
        ft.Divider(height=20, color="transparent"),
        url_input,
        ft.Divider(height=10, color="transparent"),
        nombre_input,
        ft.Divider(height=20, color="transparent"),
        calidad_label,
        fila_calidad,
        ft.Divider(height=15, color="transparent"),
        modo_label,
        fila_modo,
        ft.Divider(height=20, color="transparent"),
        progreso_label,
        barra,
        ft.Divider(height=10, color="transparent"),
        info_row,
        ft.Divider(height=20, color="transparent"),
        botones_accion,
        ft.Divider(height=20, color="transparent"),
        footer
    )

ft.app(target=main, view=ft.AppView.WEB_BROWSER)
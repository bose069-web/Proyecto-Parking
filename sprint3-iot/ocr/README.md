# ocr · servicio de lectura de matrículas

Servicio HTTP pequeño que lee la matrícula de la imagen que le manda la página
de la cámara (`app/public/camara.php` → `/ocr.php` → este servicio). Usa el
lector de siempre, `../matriculas/lee_matricula.py` (Pillow + Tesseract, sin
OpenCV).

## Arrancar en la VM

Necesita Tesseract y Pillow en el Python del sistema:

```bash
sudo apt-get install -y tesseract-ocr python3-pil
cd /opt/tarraco-parkings/sprint3-iot
bash tools/arranca_ocr.sh arranca
bash tools/arranca_ocr.sh estat      # salud: {"ok": true, "tesseract": true}
```

Escucha en el puerto **8098** (se puede cambiar con `--http-port` o
`OCR_PORT`). La aplicación lo alcanza por `host.docker.internal:8098`; en el
`.env` de la aplicación van `OCR_URL=http://host.docker.internal:8098/lee` y
`OCR_TOKEN`, el mismo valor que hay en `mqtt/credencials-laboratori.txt`.

## Rutas

| Ruta | Qué hace |
|---|---|
| `GET /salud` | `{"ok": true, "servicio": "ocr-matriculas", "tesseract": true}` o 503 si falta Tesseract |
| `POST /lee` | El cuerpo es la imagen (JPEG, PNG, WEBP o BMP, hasta 2 MB). Devuelve `{"ok": true, "matricula": "4821KJM"}` o `{"ok": false, "motivo": "..."}` |

`POST /lee` exige la cabecera `X-Tarraco-Token` cuando `OCR_TOKEN` está
definido (comparación en tiempo constante). La imagen se escribe en un
directorio temporal que se borra al acabar; los registros dicen la matrícula y
lo que ha tardado, nunca guardan la imagen.

```bash
curl -s -X POST http://127.0.0.1:8098/lee \
  -H "X-Tarraco-Token: $OCR_TOKEN" --data-binary @matricula.jpg
```

## Prueba

```bash
python3 ocr/prueba_servidor_ocr.py                # 6/6, sin token
python3 ocr/prueba_servidor_ocr.py --token prueba # 8/8, con token
```

La prueba arranca un servidor en un puerto libre y manda una matrícula
generada con Pillow. Para la prueba de extremo a extremo con la aplicación
está `tests/prueba_camara.py` en `sprint2/tarraco-parkings/`.

# Tramesa del Sprint 2 a Moodle · 29/10/2026

**Tarea 84743 · «SPRINT 2 (Implementació)» · curso 184 (0379).**
Vence el **22/11/2026 a las 00:00**, la noche del 21 al 22. Quedan 23 días y el paquete
está cerrado: esto es lo que se adjunta y lo que se escribe.

---

## 1. Qué se adjunta

| Orden | Archivo | Tamaño | Qué es |
|---|---|---|---|
| 1 | `tarraco-parkings-sprint2.zip` | 11,05 MB | El proyecto completo: código, SQL, Docker, monitorización, manuales, documento, presentación y vídeo. 114 archivos bajo `tarraco-parkings/` |
| 2 | `tarraco-parkings/docs/PRESENTACION.pdf` | 865 KB | Las 18 diapositivas en 16:9 |
| 3 | `tarraco-parkings/docs/DOCUMENTO-PRESENTACION.pdf` | 3,2 MB | 31 páginas, índice con las páginas reales |
| 4 | `tarraco-parkings/docs/VIDEO-DEMO.mp4` | 3,3 MB | 5 min 38 s; ya va dentro del ZIP, se adjunta aparte para verlo sin descomprimir |

El `.pptx` no se adjunta salvo que el profesor lo pida: el PDF se proyecta igual y no
depende de las fuentes. Está dentro del ZIP, en `docs/PRESENTACION.pptx`.

**No se sube** nada de `Maquinas/` (herramientas y VMs), ni `API/apis.txt`, ni el `.env`,
ni los certificados, ni las copias de `backups/`. El ZIP ya los excluye.

### Si Moodle rechaza el ZIP por tamaño

El límite de subida de Moodle lo fija el centro y puede ser de 10 MB. Hay una variante
ligera, generada con el mismo guion:

```bash
python3 tools/empaqueta.py --sin-video
# ../tarraco-parkings-sprint2-sin-video.zip · 113 archivos · 8,00 MB
```

En ese caso se suben el ZIP ligero **y el vídeo aparte**. El ZIP ligero no lleva el vídeo
y por eso el enlace `docs/VIDEO-DEMO.mp4` del README apunta al archivo que se adjunta
junto a él, no dentro.

---

## 2. Texto para el campo «Enlace o IP»

No hay una URL pública: la aplicación se levanta con Docker y se prueba en local. Este
es el texto que se pega en Moodle, sin inventar una dirección que no exista:

> La aplicación se despliega desde el ZIP con `docker compose up -d` y queda en
> `https://localhost` con certificado autofirmado (el navegador avisa la primera vez).
> En el aula se ha probado en la VM `sprint2-ubuntu`, en `https://127.0.0.1:8443`.
> Credenciales de prueba: cliente `pere.brau@example.com` / `Client1234`; administrador
> `admin@tarraco.local` / `Admin1234`. El arranque completo, con los siete contenedores
> y la monitorización, está en `README.md`, apartado «Arranque rápido», y en
> `docs/MANUAL_TECNICO.md`, apartado 3.

Si se quiere enseñar en vivo, la VM se arranca **desde una sesión normal**, no desde un
agente (VirtualBox es setuid y un proceso con `NoNewPrivs` no puede lanzar la máquina):

```bash
VBoxManage startvm sprint2-ubuntu --type gui
```

Contraseña de la sesión: `pere` / `pere1234`. Los siete contenedores vuelven solos.

---

## 3. Qué se ha comprobado, y cuándo

Última pasada: **29/10/2026**, con la base recreada desde cero (`docker compose down -v`
y `up -d`, más el compose de monitorización).

| Prueba | Resultado |
|---|---|
| `scripts/smoke-test.sh` dentro de la VM | **19/19** |
| `tests/e2e_client.py` desde el portátil contra el 8443 | **53/53** |
| `php -l` sobre los 39 archivos PHP (37 de `app/` y 2 de `tests/`) | 0 errores |
| `tests/pricing_test.php` | 22/22 |
| `tests/check_schema.py` | 11 tablas, 15 claves foráneas, esquema válido |
| `tests/check_sql_params.php` | 99 consultas, ningún marcador huérfano |
| `tests/check_links.py` | 96 referencias, todas resuelven |
| `tools/verifica-sintaxis.py` | 39 archivos, 0 problemas estructurales |

Las mismas pruebas se han pasado **sobre el ZIP extraído en una carpeta limpia**, no solo
sobre el árbol de trabajo: 114 archivos, sin `.env`, sin certificados y sin `__pycache__`.

### Huellas de los archivos que se suben

```
c05f282953f5096f5bea264d69accaeb4ddcbd1f1b7c9cbf93b6eeddd831478e  tarraco-parkings-sprint2.zip
c753d7ff046120615e238252f21a31833b653e522716014e6d45b194b60fd24c  tarraco-parkings-sprint2-sin-video.zip
cfcc5d8a3dc7460225961c67c6c16e14e8238e1045257f89d84d2bba640d5126  PRESENTACION.pdf
a35426d0755d608d403c04732a3556f7035e06917a34563f4ec2dcd6e7db83c2  DOCUMENTO-PRESENTACION.pdf
a15445938213b1cf46dd0166236d403388691f2b1de9266f4af8b6805c22b0c4  VIDEO-DEMO.mp4
```

Si se regenera algo, las huellas cambian: se vuelven a calcular con `sha256sum` y se
actualiza esta lista. No se copia una huella vieja.

---

## 4. Antes de pulsar «Penja aquest fitxer»

- [ ] El ZIP es el de hoy: **114 archivos, 11,05 MB**, con `tarraco-parkings/` como raíz.
- [ ] Los cuatro archivos están adjuntos (ZIP, presentación, documento y vídeo).
- [ ] El texto del apartado 2 está pegado en el campo del enlace.
- [ ] La declaración de IA del documento y de la presentación se ha leído y se corresponde
      con lo que se hizo (apartado 9 del documento y diapositiva 17).
- [ ] Se envía y Moodle responde **«S'ha tramès per qualificar»**.

## 5. Después de enviar

- [ ] Descargar el ZIP de la propia tramesa y comparar su `sha256` con el de arriba.
- [ ] Guardar una captura de «S'ha tramès per qualificar» con la fecha.
- [ ] Anotar la tramesa en el archivo de estado del curso (`ESTAT-CURS-20261026.md` o el
      que lo sustituya) y marcar la tarea 84743 como entregada.

---

*Nota de honestidad: el Sprint 1 (tarea 52194) sigue sin tramitar y es un asunto distinto.
Este documento no lo arregla ni lo sustituye.*

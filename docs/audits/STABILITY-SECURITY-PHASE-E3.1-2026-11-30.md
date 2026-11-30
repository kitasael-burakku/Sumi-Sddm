# Fase E3.1 · Concurrencia de avatares

L10 queda resuelto. La prueba de E3 hace coincidir dos operaciones del mismo UID al entrar en
`SetIconFile`, antes de que AccountsService lea los PNG. Con `45f2df4`, la comparación de bytes
reproduce el envío de la imagen equivocada. Con la corrección, cada solicitud usa una ruta distinta
y entrega exactamente el PNG de su propio recorte, comparado con un recorte independiente.

## Vida útil del PNG

`avatar set` crea un directorio temporal exclusivo con modo `0700`. La copia fuente se abre
con modo `0600` y creación exclusiva. Qt escribe el PNG con umask `077`. Los reintentos por
tamaño sólo reemplazan el PNG de esa operación.

En AccountsService 26.27.3, `user_change_icon_file_classic_authorized_cb` abre la fuente mediante
`copy_icon_file_as_caller`, con las credenciales del solicitante. Espera al lector, copia los
bytes al destino persistente, cierra el flujo y actualiza `IconFile` antes de responder a
`SetIconFile`. El callback clásico procesa la escritura del destino de forma síncrona. La CLI
mantiene la fuente hasta que termina la llamada D-Bus. Operaciones simultáneas pueden preparar
sus imágenes en paralelo y AccountsService conserva el resultado de la última escritura procesada.
[Tarball de la versión inspeccionada](https://deb.debian.org/debian/pool/main/a/accountsservice/accountsservice_26.27.3.orig.tar.bz2)

El directorio se retira tras la respuesta, ante excepciones y al interrumpir la operación con
`SIGINT`, `SIGHUP` o `SIGTERM`. La cancelación durante D-Bus puede coincidir con una copia ya
confirmada por el servicio. Un `SIGKILL` o un corte de energía puede dejar un directorio privado
en el área temporal del sistema. Ninguna invocación posterior lo reutiliza.

## Validación

- Nueve pruebas focalizadas. Cubren recorte real con Qt, PNG defectuoso, escritura con `ENOSPC`
  inyectado, servicio ausente, rechazo de `SetIconFile`, permisos, limpieza, concurrencia y
  terminación mientras la llamada D-Bus sigue abierta.
- En la VM `archlinux`, AccountsService `26.27.3-1.1` recibió el PNG con el UID de pruebas sin
  elevar privilegios. La copia persistente `root:root 0644` coincidió byte por byte con el
  recorte esperado de 512 × 512. La CLI informó `readableBySddm: true` y el directorio temporal
  quedó vacío. Se restauró el avatar anterior con su SHA-256 original y se comprobó que
  `ActiveState` e `InvocationID` de SDDM coincidieran al terminar.

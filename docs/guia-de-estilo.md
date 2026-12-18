# Guía de estilo y glosario

Cómo están escritas las traducciones, para que los cinco mods suenen igual.

## Tono

- **Tuteo**, frases cortas y naturales: «Si se activa, ves…», no «Al habilitar esta opción, el usuario podrá…».
- **Mayúscula solo al principio**: «Bordes de chunk», no «Bordes De Chunk».
- Traduce **lo que hace la opción**, no palabra por palabra. Si la descripción en inglés no se entiende, mira el código del mod.
- «Activar/desactivar», nunca «habilitar/deshabilitar».

## Nombres de opciones

- `name` es la etiqueta de la lista. Máximo **42 caracteres**: la etiqueta más larga marca el ancho de toda la columna.
- `prettyName` sale al activar la opción («Cámara libre: ACTIVADO»), así que tiene que quedar bien delante de los dos puntos.
- Las opciones de una misma función empiezan igual: «Zoom: FOV máximo», «Pegar: ignorar entidades».
- Si una descripción menciona otra opción, usa **su nombre en español**, tal como aparece en la lista. Si cambias un nombre, búscalo también en las descripciones. El buscador de malilib encuentra las opciones tanto por el nombre interno en inglés como por la etiqueta.

## Técnico

- No cambies los `%s`, `%d`, `{0}` ni los códigos `§`, y deja los `%` **en el mismo orden** que en inglés.
- Respeta los saltos de línea `\n`: los tooltips no se ajustan solos, así que reparte el texto en líneas cortas.

## Se queda en inglés

stack, chunk, subchunk, tick, random tick, hitbox, spawn, spawnear, despawn, spawner, mob, mobcap, redstone, vanilla, HUD, tooltip, hotbar, FOV, yaw, pitch, lazy, schematic, litematic, scoreboard, Overworld, Snap Aim, After Clicker

## Glosario

| Inglés | Español |
| :--- | :--- |
| hotkey, keybind | atajo |
| item | objeto |
| slot | ranura |
| GUI, screen | pantalla, menú |
| overlay | superposición |
| preset | preajuste |
| default | por defecto |
| range | rango, alcance |
| ghost block | bloque fantasma |
| crash | crasheo, crashear |
| craft, recipe | craftear, receta |
| schematic | el schematic, los schematics |
| placement | colocación |
| sub-region | subregión |
| Easy Place | colocación fácil |
| pick block | copiar bloque |
| tool item | objeto herramienta |
| material list | lista de materiales |
| schematic verifier | verificador |
| enclosing box | caja envolvente |
| directory | carpeta |
| off hand, main hand | mano secundaria, mano principal |
| Generic, Lists (pestañas) | General, Listas |

Los bloques, objetos, mobs y estructuras se llaman **como en el `es_es` oficial de Minecraft**: saco (*bundle*), cofre de ender, canalizador (*conduit*), magnetita (*lodestone*), apiario (*beehive*), colmena (*bee nest*), azulejo (*glazed terracotta*), gorgonia (*coral fan*), lavagante (*strider*)…

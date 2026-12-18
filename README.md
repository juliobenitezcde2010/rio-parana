# Monitoreo nivel del Río Paraná

Página que muestra el nivel y el caudal del río Paraná desde Brasil hasta Corrientes, con foco en Ciudad del Este. Se actualiza sola cada 2 horas, de 6 a 22 (hora de Paraguay).

## Qué muestra

- **Hoy:** el nivel de Ciudad del Este en un corte del río, contra lo normal para la época.
- **Último año:** Ciudad del Este y Puerto Iguazú contra el rango normal.
- **Caudal:** lo que sueltan Itaipú, Porto Primavera y Salto Caxias.
- **Nivel en la cuenca:** 13 estaciones, de Andresito a Corrientes, con su estado.
- **Lluvia y pronóstico:** lluvia de los últimos y próximos 7 días por zona, y la tendencia del caudal según GloFAS.
- **Histórico:** grandes crecidas (1983, 1992, 2014), Corrientes desde 1901 y las tres crecidas más altas de cada estación.

## Fuentes

| Fuente | Qué da |
|---|---|
| [DMH Paraguay](https://www.meteorologia.gov.py/nivel-rio/) | Nivel diario de Ciudad del Este, Encarnación y Ayolas |
| [INA Argentina](https://alerta.ina.gob.ar/) | Nivel diario de 10 estaciones del Paraná y el Iguazú |
| [ONS Brasil](https://dados.ons.org.br/) | Caudal por hora de Itaipú y de las represas aguas arriba |
| [Open-Meteo](https://open-meteo.com/) | Lluvia y pronóstico de caudal GloFAS |

Lo normal es el rango de la misma época (±7 días) dejando afuera el 10 % de los días más bajos y el 10 % más altos: desde 1996 para el INA y desde que empieza cada serie para la DMH.

## Cómo funciona

1. `.github/workflows/actualizar.yml` corre `scripts/actualizar.py` cada 2 horas.
2. El script baja los datos nuevos, los suma al historial en `data/` y escribe `docs/data.json`.
3. Si hubo cambios, los guarda en el repositorio y GitHub Pages vuelve a publicar `docs/`.
4. Si una fuente no responde, se mantiene su último dato y se reintenta en la próxima corrida.

Para correrlo a mano: `python scripts/actualizar.py` (Python 3.10 o más nuevo, sin dependencias externas; usa `curl`).

## Puesta en marcha (una sola vez)

1. **Settings > Pages:** en *Build and deployment* elegir *Deploy from a branch*, rama `main`, carpeta `/docs`.
2. **Actions:** correr una vez *Actualizar datos del río Paraná* con *Run workflow* para probar.

Para decidir algo ante una crecida, seguí los avisos oficiales de Itaipú, la DMH y la SEN.

// DATOS DE PRUEBA: todo es inventado. "hoy" es fijo para que las fechas no cambien.
const HOY = "2026-12-30";
const DISCO = {
  total: 638, libre: 21.8, dias: 19, otros: 202.5,
  carpetas: [
    { nombre: "Proyectos", gb: 126.5 },
    { nombre: "AppData",   gb: 98.3 },
    { nombre: "Descargas", gb: 84.2, cambio: 8.2 },
    { nombre: "Programas", gb: 63.0 },
    { nombre: "Windows",   gb: 41.7 },
  ],
};
// Los mismos campos que publica Nexus en status.json, con el tamaño ya en GB
const NEXUS = {
  hora: "hoy 09:12", moved: 14, errors: 0,
  expiring: [
    { name: "curso-fotografia.mp4",   removalDate: "2026-12-31", action: "trash", gb: 1.9 },
    { name: "Presentación final.pptx", removalDate: "2026-12-31", action: "trash", gb: 0.6 },
    { name: "manual-impresora.pdf",   removalDate: "2026-12-31", action: "trash", gb: 0.4 },
    { name: "capturas-diciembre",     removalDate: "2026-12-31", action: "trash", gb: 0.3 },
    { name: "instalador-viejo.zip",   removalDate: "2027-01-02", action: "trash", gb: 2.4 },
    { name: "factura-noviembre.pdf",  removalDate: "2027-01-02", action: "trash", gb: 0.1 },
  ],
};

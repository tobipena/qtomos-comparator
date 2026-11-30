# Muestras de prueba

Copias exactas de los antecedentes de la tesina. Se incluyen dentro del repositorio de la aplicación para que las pruebas no dependan de carpetas externas.

- `ghz-historico.json`: archivo histórico seleccionado en P01.1; origen del equipo no confirmado por sus metadatos. SHA-256: `97261f60ae42694267aa5b6876f2c42bf94f3e991b608e7594206ad6f00a3d37`.
- `ghz-sim-run_1.json`: ejecución del alumno con BasicSimulator, qtomos 0.1.6 y SpinQit 0.2.4, seleccionada en P01.1. SHA-256: `7a4eba7bf1b563e38864c231f55e7e335574f42c591c9388b4ce7ad326cd9dd6`.
- `tomografia-actual-construida.json`: ejemplo de formato construido en E01.2 con los conteos del histórico. No es una adquisición adicional ni una simulación realizada; su campo `mode=sim` es de prueba.

Las pruebas generan variantes inválidas en memoria, modificando una condición a la vez. No sobrescriben estas muestras ni alteran archivos originales de adquisición. Las variantes de QPU construidas comprueban estructura; no equivalen a ejecutar hardware.

<?php
declare(strict_types=1);

/**
 * Configuración general de la aplicación.
 * Los valores sensibles llegan por variables de entorno (docker-compose/.env).
 */
return [
    'app' => [
        'name'     => 'Tarraco Parkings',
        'env'      => getenv('APP_ENV') ?: 'production',
        'url'      => getenv('APP_URL') ?: 'https://tarraco.local',
        'timezone' => getenv('APP_TIMEZONE') ?: 'Europe/Madrid',
    ],
    'session' => [
        'name'     => 'TARRACO_SESSID',
        'lifetime' => 3600,
    ],
    'business' => [
        // Tolerancias del control de acceso, en minutos.
        'margen_entrada' => 30,
        'margen_salida'  => 15,
        // Minutos que una reserva pendiente de pago bloquea su plaza.
        'bloqueo_pendiente' => 15,
    ],
    // Puente HTTP -> MQTT del Sprint 3. Si `puente_url` está vacío, la
    // aplicación no avisa a ninguna barrera: es el comportamiento del Sprint 2
    // y el que se usa cuando no hay broker. En la VM se rellena desde el .env.
    'mqtt' => [
        'puente_url'   => getenv('PONT_URL') ?: '',
        'puente_token' => getenv('PONT_TOKEN') ?: '',
    ],
    // Servicio de lectura de matrículas del Sprint 3 (la cámara de la web).
    // Si `url` está vacía, la página de la cámara se ve pero no puede leer:
    // el control de acceso manual sigue funcionando como siempre.
    'ocr' => [
        'url'   => getenv('OCR_URL') ?: '',
        'token' => getenv('OCR_TOKEN') ?: '',
    ],
];

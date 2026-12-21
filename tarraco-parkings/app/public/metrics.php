<?php
declare(strict_types=1);

require_once __DIR__ . '/../src/bootstrap.php';

// Las métricas incluyen los ingresos y la ocupación: no son públicas. Las
// pide Prometheus desde la red de Docker (172.16.0.0/12) y se consultan desde
// la propia VM (loopback, o la puerta de enlace de Docker si se entra por el
// puerto publicado). Desde fuera, 403.
if (!Metrics::origenPermitido(Security::ipCliente())) {
    http_response_code(403);
    header('Content-Type: text/plain; charset=utf-8');
    exit("Las métricas solo se sirven a la red interna.\n");
}

header('Content-Type: text/plain; version=0.0.4; charset=utf-8');
header('Cache-Control: no-store');

echo Metrics::render();

#!/bin/sh
set -e

mkdir -p /root/.aws/emulator /certs/9297

# Inicia AWS Emulator escuchando en 0.0.0.0:9297 dentro de la subnet privada
aws-emulator -p 9297 &
EMU_PID=$!

# Exporta el certificado TLS (ca.pem) y las credenciales SigV4 efímeras al volumen compartido
for i in $(seq 1 40); do
  if [ -f /root/.aws/emulator/9297/ca.pem ] && [ -f /root/.aws/emulator/9297/emulator_credentials ]; then
    cp -f /root/.aws/emulator/9297/ca.pem /certs/9297/ca.pem
    cp -f /root/.aws/emulator/9297/emulator_credentials /certs/9297/emulator_credentials
    chmod 644 /certs/9297/ca.pem /certs/9297/emulator_credentials
    echo "[aws-emulator] Certificado TLS y credenciales SigV4 exportados en /certs/9297/"
    break
  fi
  sleep 0.5
done

wait "$EMU_PID"

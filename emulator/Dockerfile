FROM public.ecr.aws/amazonlinux/amazonlinux:2023-minimal

# Descarga e instala el paquete RPM oficial LTS de AWS Emulator (x86_64)
ADD https://downloads.aws.com/aws-emulator/packages/aws-emulator/LTS/latest/aws-emulator-x86_64.rpm /tmp/aws-emulator.rpm
RUN rpm -i /tmp/aws-emulator.rpm && rm -f /tmp/aws-emulator.rpm

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/entrypoint.sh && chmod +x /usr/local/bin/entrypoint.sh

ENV HOME=/root \
    EMULATOR_BIND_ADDRESS=0.0.0.0

EXPOSE 9297

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]

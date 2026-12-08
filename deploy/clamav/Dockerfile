FROM clamav/clamav:1.4

USER root
RUN apk add --no-cache python3

WORKDIR /app
COPY backend/app/services/clamav_http_gateway.py /app/clamav_http_gateway.py

ENV MEDICAL_DOCUMENT_SCANNER_HOST=127.0.0.1 \
    MEDICAL_DOCUMENT_SCANNER_PORT=3310 \
    CLAMAV_GATEWAY_HOST=0.0.0.0 \
    CLAMAV_GATEWAY_PORT=8080

EXPOSE 8080 3310

HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)"

CMD ["/bin/sh", "-c", "/init & sleep 10 && exec python3 /app/clamav_http_gateway.py"]

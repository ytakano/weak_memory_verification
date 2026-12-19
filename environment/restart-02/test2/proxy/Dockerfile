# The egress filter of the restart-02 test2 sandbox: mitmproxy with the wmv_filter addon.
# Built by runner.restart_02_test2_images; the registration freezes the image ID.
FROM python:3.12-slim
RUN pip install --no-cache-dir mitmproxy==12.3.2 \
    && pip freeze > /opt/proxy-requirements.lock \
    && useradd --uid 1000 --create-home --home-dir /home/filter filter
COPY wmv_filter.py /opt/wmv-proxy/wmv_filter.py
USER 1000:1000
WORKDIR /home/filter
ENTRYPOINT ["mitmdump", "--set", "confdir=/conf", "--listen-host", "0.0.0.0", "--listen-port", "3128", \
            "--mode", "regular", "--set", "connection_strategy=lazy", "--set", "upstream_cert=false", \
            "--set", "flow_detail=0", "--set", "termlog_verbosity=warn", "--set", "http2=true", \
            "-s", "/opt/wmv-proxy/wmv_filter.py"]

FROM grafana/grafana:11.4.0
LABEL org.opencontainers.image.source=https://github.com/mrvnbck/RandomNumber_SE2

# Datasource + Dashboard werden ins Image provisioniert (kein Klicken im UI noetig)
COPY provisioning/ /etc/grafana/provisioning/
COPY dashboards/ /var/lib/grafana/dashboards/

# Config per Environment (12-Factor III) - im Cluster ueberschreibbar
ENV PROMETHEUS_URL=http://prometheus:9090 \
    GF_AUTH_ANONYMOUS_ENABLED=true \
    GF_AUTH_ANONYMOUS_ORG_ROLE=Admin \
    GF_AUTH_DISABLE_LOGIN_FORM=true

EXPOSE 3000

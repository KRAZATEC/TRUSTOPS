FROM quay.io/keycloak/keycloak:26.8.4@sha256:d6fa62cdbf02f731d58ecc23d26dc90d3696a7bd839d6452189ad19b454bb165
COPY --chown=1000:0 synthetic-realm.json /opt/keycloak/data/import/synthetic-realm.json

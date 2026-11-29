ARG BASE
FROM ${BASE}
ARG KIND
COPY support-deps.sh /usr/local/share/xolt/support-deps.sh
RUN bash /usr/local/share/xolt/support-deps.sh "$KIND" && \
    dpkg-query -W > /usr/local/share/xolt/packages.tsv && \
    rm -rf /var/lib/apt/lists/*

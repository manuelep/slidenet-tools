# Ambiente di compilazione LaTeX per le presentazioni del progetto.
# Per fissare le versioni: costruire una volta e pubblicare l'immagine su un registry,
# oppure cambiare BASE_IMAGE con un tag datato.
ARG BASE_IMAGE=debian:bookworm-slim
FROM ${BASE_IMAGE}

ENV DEBIAN_FRONTEND=noninteractive
# Adatta i pacchetti linguistici (texlive-lang-*) alle lingue delle tue presentazioni.
RUN apt-get update && apt-get install -y --no-install-recommends \
        bash latexmk make ca-certificates ghostscript \
        texlive-latex-base texlive-latex-recommended texlive-latex-extra \
        texlive-fonts-recommended texlive-fonts-extra \
        texlive-pictures texlive-lang-italian texlive-lang-english \
        texlive-plain-generic \
    && rm -rf /var/lib/apt/lists/*

COPY build-tex.sh /usr/local/bin/build-tex
COPY check-filenames.sh /usr/local/bin/check-filenames
RUN sed -i 's/\r$//' /usr/local/bin/build-tex /usr/local/bin/check-filenames \
    && chmod +x /usr/local/bin/build-tex /usr/local/bin/check-filenames

WORKDIR /work
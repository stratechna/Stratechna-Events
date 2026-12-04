# Stratechna Events — Hi.Events com a marca Stratechna.
#
# A versão do Hi.Events está FIXA. Actualizar é mudar esta linha, de propósito:
# o aplicar.py falha o build se alguma troca deixar de encaixar, e o verificar.sh
# (no workflow) falha se o nome do upstream aparecer fora da atribuição — ou se a
# atribuição exigida pela licença desaparecer.
ARG HIEVENTS_VERSION=v1.9.0-beta
FROM daveearley/hi.events-all-in-one:${HIEVENTS_VERSION}
ARG HIEVENTS_VERSION

LABEL org.opencontainers.image.source="https://github.com/stratechna/Stratechna-Events" \
      org.opencontainers.image.title="Stratechna Events" \
      org.opencontainers.image.vendor="Stratechna" \
      org.opencontainers.image.version="${HIEVENTS_VERSION}" \
      org.opencontainers.image.base.name="daveearley/hi.events-all-in-one:${HIEVENTS_VERSION}"

# Configuração oficial do Hi.Events (o server.js passa as VITE_* ao browser em
# window.hievents). Os compose dos clientes podem sobrepor-se.
ENV APP_NAME="Stratechna Events" \
    MAIL_FROM_NAME="Stratechna Events" \
    VITE_APP_NAME="Stratechna Events" \
    VITE_APP_FAVICON="/manifest-icons/favicon.svg" \
    VITE_APP_LOGO_LIGHT="/logos/stratechna-events-text.svg" \
    VITE_APP_LOGO_DARK="/logos/stratechna-events-stacked.svg" \
    VITE_APP_PRIMARY_COLOR="#1a2a33" \
    VITE_APP_SECONDARY_COLOR="#b20009" \
    VITE_TOS_URL="https://stratechna.com/termos-de-servico/" \
    VITE_PRIVACY_URL="https://stratechna.com/politica-de-privacidade/" \
    VITE_PLATFORM_SUPPORT_EMAIL="suporte@stratechna.com" \
    VITE_HIDE_ABOUT_LINK="true"

# Imagens próprias (logótipos, favicons) e trocas por padrão com mínimo
COPY branding/ficheiros/ /tmp/branding/ficheiros/
COPY branding/aplicar.py /tmp/branding/aplicar.py
# Lista de espera (04-12-2026): emails e textos da página pública em PT-PT/ES/FR, data da oferta no fuso do evento
COPY branding/lista_espera.py /tmp/branding/lista_espera.py
RUN python3 /tmp/branding/aplicar.py && python3 /tmp/branding/lista_espera.py && rm -rf /tmp/branding

# Entrar com a palavra-passe da caixa de correio (30-11-2026), como no Docs, no Chat e no Sign.
# Regra do Vítor: todas as apps do Orbit herdam as credenciais estabelecidas uma única vez.
# O LoginService chama Caixa::preparar() antes do jwtAuth->attempt: se a caixa aceitar a palavra-passe,
# ela é gravada no Events e o login segue como sempre. Falha o build se o padrão deixar de encaixar.
COPY branding/stratechna/ /app/backend/app/Stratechna/
RUN set -eu; \
    F=/app/backend/app/Services/Domain/Auth/LoginService.php; \
    python3 - "$F" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
a = "    public function authenticate(string $email, string $password, ?int $requestedAccountId): LoginResponse\n    {\n"
assert s.count(a) == 1, "LoginService::authenticate mudou"
s = s.replace(a, a + "        \\HiEvents\\Stratechna\\Caixa::preparar($email, $password);\n", 1)
open(p, "w").write(s)
PY
RUN set -eu; \
    php -l /app/backend/app/Stratechna/Caixa.php; \
    php -l /app/backend/app/Services/Domain/Auth/LoginService.php; \
    grep -q 'Stratechna\\Caixa::preparar' /app/backend/app/Services/Domain/Auth/LoginService.php; \
    chown -R www-data:www-data /app/backend/app/Stratechna 2>/dev/null || true; \
    echo "Entrada pela caixa: pronta"

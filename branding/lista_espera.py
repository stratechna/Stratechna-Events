"""Lista de espera em PT-PT, ES e FR (04-12-2026).

O Hi.Events traz a lista de espera desde a 1.8, mas os três emails (inscrição, lugar livre, oferta expirada) e
quatro textos da página pública só existem em inglês. Aqui:
  1. acrescentam-se as traduções em backend/lang/{pt,es,fr}.json — só as chaves que faltam, nunca se sobrepõe;
  2. trocam-se os valores ingleses nos catálogos compilados do frontend (pt-*, es-*, fr-*.js, cliente e servidor),
     pela chave do Lingui e pelo valor inglês exacto;
  3. a data de fim da oferta passa a ser escrita no fuso do evento e na língua do email (era sempre
     «December 5, 2026 at 3:00 PM (UTC)»).
Falha o build se algum padrão deixar de encaixar.
"""
import json
import pathlib
import re
import sys

BACK = pathlib.Path("/app/backend")
FRONT = pathlib.Path("/app/frontend/dist")
erros = []

BACKEND = {
    "You're on the waitlist!": {
        "pt": "Está na lista de espera!", "es": "¡Está en la lista de espera!", "fr": "Vous êtes sur la liste d'attente !"},
    "You have been added to the waitlist for **:product** for the event **:event**.": {
        "pt": "O seu nome está na lista de espera de **:product** para o evento **:event**.",
        "es": "Su nombre está en la lista de espera de **:product** para el evento **:event**.",
        "fr": "Votre nom figure sur la liste d'attente pour **:product** de l'événement **:event**."},
    "You have been added to the waitlist for the event **:event**.": {
        "pt": "O seu nome está na lista de espera do evento **:event**.",
        "es": "Su nombre está en la lista de espera del evento **:event**.",
        "fr": "Votre nom figure sur la liste d'attente de l'événement **:event**."},
    "We'll notify you as soon as a spot becomes available.": {
        "pt": "Avisamos assim que abrir um lugar.", "es": "Le avisaremos en cuanto quede una plaza libre.",
        "fr": "Nous vous préviendrons dès qu'une place se libère."},
    "A spot has opened up for :event!": {
        "pt": "Abriu um lugar para :event!", "es": "¡Ha quedado libre una plaza para :event!",
        "fr": "Une place s'est libérée pour :event !"},
    "A spot has opened up!": {
        "pt": "Abriu um lugar!", "es": "¡Ha quedado libre una plaza!", "fr": "Une place s'est libérée !"},
    "Great news! A spot has become available for **:product** for the event **:event**.": {
        "pt": "Boas notícias! Abriu um lugar em **:product** para o evento **:event**.",
        "es": "¡Buenas noticias! Ha quedado libre una plaza de **:product** para el evento **:event**.",
        "fr": "Bonne nouvelle ! Une place s'est libérée pour **:product** de l'événement **:event**."},
    "Great news! A spot has become available for the event **:event**.": {
        "pt": "Boas notícias! Abriu um lugar para o evento **:event**.",
        "es": "¡Buenas noticias! Ha quedado libre una plaza para el evento **:event**.",
        "fr": "Bonne nouvelle ! Une place s'est libérée pour l'événement **:event**."},
    "An order has been reserved for you. Click the button below to complete your purchase.": {
        "pt": "Reservámos um pedido em seu nome. Carregue no botão abaixo para o concluir.",
        "es": "Hemos reservado un pedido a su nombre. Pulse el botón de abajo para completarlo.",
        "fr": "Une commande a été réservée à votre nom. Cliquez sur le bouton ci-dessous pour la finaliser."},
    "This offer expires on :date. Please complete your order before it expires.": {
        "pt": "A oferta termina a :date. Conclua o pedido antes disso; depois, o lugar passa à pessoa seguinte.",
        "es": "La oferta caduca el :date. Complete el pedido antes; después, la plaza pasa a la siguiente persona.",
        "fr": "L'offre expire le :date. Finalisez la commande avant ; ensuite, la place passe à la personne suivante."},
    "Complete Your Order": {"pt": "Concluir o pedido", "es": "Completar el pedido", "fr": "Finaliser la commande"},
    "Your waitlist offer has expired": {
        "pt": "A sua oferta da lista de espera terminou", "es": "Su oferta de la lista de espera ha caducado",
        "fr": "Votre offre de la liste d'attente a expiré"},
    "Unfortunately, your waitlist offer for **:product** for the event **:event** has expired.": {
        "pt": "A sua oferta da lista de espera de **:product** para o evento **:event** terminou.",
        "es": "Su oferta de la lista de espera de **:product** para el evento **:event** ha caducado.",
        "fr": "Votre offre de la liste d'attente pour **:product** de l'événement **:event** a expiré."},
    "Unfortunately, your waitlist offer for the event **:event** has expired.": {
        "pt": "A sua oferta da lista de espera do evento **:event** terminou.",
        "es": "Su oferta de la lista de espera del evento **:event** ha caducado.",
        "fr": "Votre offre de la liste d'attente de l'événement **:event** a expiré."},
    "If you are still interested, you may rejoin the waitlist from the event page.": {
        "pt": "Se ainda tiver interesse, pode voltar a entrar na lista de espera na página do evento.",
        "es": "Si todavía le interesa, puede volver a apuntarse a la lista de espera en la página del evento.",
        "fr": "Si cela vous intéresse toujours, vous pouvez vous réinscrire sur la liste d'attente depuis la page de l'événement."},
    "You are already on the waitlist for this product": {
        "pt": "Já está na lista de espera deste bilhete.", "es": "Ya está en la lista de espera de esta entrada.",
        "fr": "Vous êtes déjà sur la liste d'attente pour ce billet."},
    "Waitlist is not enabled for this product": {
        "pt": "Este bilhete não tem lista de espera.", "es": "Esta entrada no tiene lista de espera.",
        "fr": "Ce billet n'a pas de liste d'attente."},
    "This waitlist entry cannot be cancelled": {
        "pt": "Esta inscrição na lista de espera já não pode ser anulada.",
        "es": "Esta inscripción en la lista de espera ya no se puede anular.",
        "fr": "Cette inscription sur la liste d'attente ne peut plus être annulée."},
    "View Event": {"pt": "Ver o evento", "es": "Ver el evento", "fr": "Voir l'événement"},
}

# Chave do Lingui → (valor inglês compilado, {língua: valor})
FRONTEND = {
    "dLouFI": (["Join Waitlist for ", ["productDisplayName"]], {
        "pt": ["Entrar na lista de espera — ", ["productDisplayName"]],
        "es": ["Apuntarse a la lista de espera — ", ["productDisplayName"]],
        "fr": ["Rejoindre la liste d'attente — ", ["productDisplayName"]]}),
    "iy+M+c": (["We'll notify you by email if a spot becomes available for ", ["productDisplayName"], "."], {
        "pt": ["Avisamos por email se abrir um lugar em ", ["productDisplayName"], "."],
        "es": ["Le avisaremos por email si queda libre una plaza de ", ["productDisplayName"], "."],
        "fr": ["Nous vous préviendrons par e-mail si une place se libère pour ", ["productDisplayName"], "."]}),
    "TwnTPy": ("Waitlist offer expired", {
        "pt": "A oferta da lista de espera terminou", "es": "La oferta de la lista de espera ha caducado",
        "fr": "L'offre de la liste d'attente a expiré"}),
    "fT9VLt": ("Your waitlist offer has expired and we were unable to complete your order. Please rejoin the "
               "waitlist to be notified when more spots become available.", {
        "pt": "A sua oferta da lista de espera terminou e o pedido não foi concluído. Volte a entrar na lista de "
              "espera para ser avisado quando abrirem mais lugares.",
        "es": "Su oferta de la lista de espera ha caducado y el pedido no se ha completado. Vuelva a apuntarse a la "
              "lista de espera para recibir un aviso cuando queden más plazas libres.",
        "fr": "Votre offre de la liste d'attente a expiré et la commande n'a pas été finalisée. Réinscrivez-vous sur "
              "la liste d'attente pour être prévenu lorsque d'autres places se libèrent."}),
}

# 1. backend
for lingua in ("pt", "es", "fr"):
    f = BACK / "lang" / f"{lingua}.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    novas = 0
    for en, tr in BACKEND.items():
        if en not in d or d[en] == en:
            d[en] = tr[lingua]
            novas += 1
    f.write_text(json.dumps(d, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    print(f"lista de espera: {lingua}.json +{novas}")

# 2. frontend compilado
dec = json.JSONDecoder()
for lingua in ("pt", "es", "fr"):
    ficheiros = [p for p in FRONT.glob(f"*/assets/{lingua}-*.js") if not p.name.startswith("pt-br-")]
    if len(ficheiros) < 2:
        erros.append(f"catálogos {lingua}-*.js: {len(ficheiros)} (esperava cliente e servidor)")
    for p in ficheiros:
        s = p.read_text(encoding="utf-8")
        for chave, (en, tr) in FRONTEND.items():
            m = re.search(r'"' + re.escape(chave) + r'":', s)
            if not m:
                erros.append(f"{p.name}: chave {chave} ausente")
                continue
            valor, fim = dec.raw_decode(s, m.end())
            if valor == tr[lingua]:
                continue
            if valor != en:
                erros.append(f"{p.name}: {chave} já não é o texto inglês esperado ({str(valor)[:60]})")
                continue
            novo = json.dumps(tr[lingua], ensure_ascii=False)
            assert "`" not in novo and "${" not in novo
            s = s[:m.end()] + novo + s[fim:]
        p.write_text(s, encoding="utf-8")
    print(f"lista de espera: {len(ficheiros)} catálogos {lingua}")

# 3. data do fim da oferta no fuso do evento e na língua do email
f = BACK / "app/Mail/Waitlist/WaitlistOfferMail.php"
s = f.read_text(encoding="utf-8")
a = "return Carbon::parse($expiresAt)->isoFormat('MMMM D, YYYY [at] h:mm A (z)');"
b = ("return Carbon::parse($expiresAt, 'UTC')->setTimezone($this->event->getTimezone() ?: 'UTC')"
     "->locale(app()->getLocale())->isoFormat('LLL (z)');")
if s.count(b) == 1:
    pass
elif s.count(a) != 1:
    erros.append("WaitlistOfferMail::formatOfferExpiry mudou")
else:
    f.write_text(s.replace(a, b), encoding="utf-8")

if erros:
    print("\n".join("ERRO: " + e for e in erros), file=sys.stderr)
    sys.exit(1)
print("lista de espera: pronta")

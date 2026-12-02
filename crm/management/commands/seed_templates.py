from django.core.management.base import BaseCommand

from crm.models import MessageTemplate

TEXTS = {
    "pt": (
        "Apresentação da {{company}} à {{store_name}}",
        "Olá, equipa da {{store_name}}!\n\nChamo-me {{sender_name}} e gostaria de apresentar a {{company}}. O nosso catálogo inclui bonecos de peluche religiosos, como Jesus, Maria e santos, além de outras linhas de peluches e produtos infantis.\n\nGostaria de saber se têm interesse em conhecer o catálogo e conversar sobre uma possível revenda na vossa loja.\n\nCom quem posso falar sobre compras?\n\nObrigado pela atenção.\n{{signature}}",
        "Olá, equipa da {{store_name}}! Sou {{sender_name}}, da {{company}}. Temos bonecos de peluche religiosos e outras linhas infantis. Gostaria de saber com quem posso falar sobre apresentar o catálogo à vossa loja. Obrigado!\n{{signature}}",
    ),
    "es": (
        "Presentación de {{company}} a {{store_name}}",
        "Hola, equipo de {{store_name}}:\n\nMe llamo {{sender_name}} y me gustaría presentarles {{company}}. Nuestro catálogo incluye muñecos de peluche religiosos, como Jesús, María y santos, además de otras líneas de peluches y productos infantiles.\n\n¿Les interesaría conocer el catálogo y conversar sobre una posible distribución en su tienda?\n\n¿Con quién podría hablar sobre compras?\n\nGracias por su atención.\n{{signature}}",
        "¡Hola, equipo de {{store_name}}! Soy {{sender_name}}, de {{company}}. Ofrecemos muñecos de peluche religiosos y otras líneas infantiles. ¿Con quién podría hablar para presentar nuestro catálogo a su tienda? ¡Gracias!\n{{signature}}",
    ),
    "it": (
        "Presentazione di {{company}} a {{store_name}}",
        "Buongiorno al team di {{store_name}},\n\nmi chiamo {{sender_name}} e vorrei presentarvi {{company}}. Il nostro catalogo comprende bambole di peluche a tema religioso, come Gesù, Maria e i santi, oltre ad altre linee di peluche e prodotti per bambini.\n\nVi interesserebbe conoscere il catalogo e valutare una possibile rivendita nel vostro negozio?\n\nCon chi posso parlare degli acquisti?\n\nGrazie per l’attenzione.\n{{signature}}",
        "Buongiorno al team di {{store_name}}! Sono {{sender_name}} di {{company}}. Proponiamo bambole di peluche a tema religioso e altre linee per bambini. Con chi posso parlare per presentare il nostro catalogo al vostro negozio? Grazie!\n{{signature}}",
    ),
    "fr": (
        "Présentation de {{company}} à {{store_name}}",
        "Bonjour à l’équipe de {{store_name}},\n\nJe m’appelle {{sender_name}} et je souhaite vous présenter {{company}}. Notre catalogue comprend des poupées en peluche à thème religieux, représentant notamment Jésus, Marie et des saints, ainsi que d’autres gammes de peluches et de produits pour enfants.\n\nSouhaiteriez-vous découvrir notre catalogue et discuter d’une éventuelle revente dans votre boutique ?\n\nÀ qui puis-je m’adresser pour les achats ?\n\nMerci de votre attention.\n{{signature}}",
        "Bonjour à l’équipe de {{store_name}} ! Je suis {{sender_name}}, de {{company}}. Nous proposons des poupées en peluche à thème religieux et d’autres gammes pour enfants. À qui puis-je présenter notre catalogue pour votre boutique ? Merci !\n{{signature}}",
    ),
}


class Command(BaseCommand):
    help = "Cria os oito modelos iniciais sem sobrescrever suas edições."

    def handle(self, *args, **kwargs):
        for language, (subject, email, copy) in TEXTS.items():
            MessageTemplate.objects.get_or_create(
                language=language, channel="email", defaults={"subject": subject, "body": email}
            )
            MessageTemplate.objects.get_or_create(
                language=language, channel="copy", defaults={"subject": "", "body": copy}
            )
        self.stdout.write(
            self.style.SUCCESS("Modelos disponíveis; edições existentes preservadas.")
        )

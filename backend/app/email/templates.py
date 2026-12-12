"""Transactional email texts in the six interface languages (spec §3.2)."""

from html import escape

from app.email.base import EmailMessage
from app.models.enums import Language

_RESET: dict[Language, dict[str, str]] = {
    Language.FR: {
        "subject": "Réinitialise ton mot de passe",
        "intro": "Tu as demandé à réinitialiser le mot de passe de ton compte AI Study Assistant.",
        "action": "Choisir un nouveau mot de passe",
        "expiry": "Ce lien fonctionne une seule fois, pendant {minutes} minutes.",
        "ignore": "Si tu n'es pas à l'origine de cette demande, ignore cet email : "
        "ton mot de passe reste inchangé.",
    },
    Language.AR: {
        "subject": "إعادة تعيين كلمة المرور",
        "intro": "طلبت إعادة تعيين كلمة مرور حسابك في AI Study Assistant.",
        "action": "اختيار كلمة مرور جديدة",
        "expiry": "يعمل هذا الرابط مرة واحدة فقط، لمدة {minutes} دقيقة.",
        "ignore": "إذا لم تطلب ذلك، تجاهل هذه الرسالة: تبقى كلمة مرورك كما هي.",
    },
    Language.EN: {
        "subject": "Reset your password",
        "intro": "You asked to reset the password of your AI Study Assistant account.",
        "action": "Choose a new password",
        "expiry": "This link works once, for {minutes} minutes.",
        "ignore": "If you didn't ask for this, ignore this email: your password stays the same.",
    },
    Language.DE: {
        "subject": "Passwort zurücksetzen",
        "intro": "Du hast angefordert, das Passwort deines AI-Study-Assistant-Kontos "
        "zurückzusetzen.",
        "action": "Neues Passwort wählen",
        "expiry": "Dieser Link funktioniert einmal, {minutes} Minuten lang.",
        "ignore": "Wenn du das nicht warst, ignoriere diese E-Mail: Dein Passwort bleibt "
        "unverändert.",
    },
    Language.IT: {
        "subject": "Reimposta la password",
        "intro": "Hai chiesto di reimpostare la password del tuo account AI Study Assistant.",
        "action": "Scegli una nuova password",
        "expiry": "Questo link funziona una sola volta, per {minutes} minuti.",
        "ignore": "Se non sei stato tu, ignora questa email: la tua password non cambia.",
    },
    Language.ES: {
        "subject": "Restablece tu contraseña",
        "intro": "Has pedido restablecer la contraseña de tu cuenta de AI Study Assistant.",
        "action": "Elegir una nueva contraseña",
        "expiry": "Este enlace funciona una sola vez, durante {minutes} minutos.",
        "ignore": "Si no lo has pedido tú, ignora este correo: tu contraseña no cambia.",
    },
}


def password_reset_email(
    *, to: str, language: Language, link: str, ttl_minutes: int
) -> EmailMessage:
    t = _RESET[language]
    expiry = t["expiry"].format(minutes=ttl_minutes)
    direction = "rtl" if language == Language.AR else "ltr"
    text = f"{t['intro']}\n\n{t['action']} :\n{link}\n\n{expiry}\n\n{t['ignore']}\n"
    html = (
        f'<div dir="{direction}" lang="{language.value}" '
        'style="font-family:system-ui,sans-serif;color:#17152B;max-width:520px">'
        f"<p>{escape(t['intro'])}</p>"
        f'<p><a href="{escape(link, quote=True)}" style="display:inline-block;'
        "background:#6654D9;color:#fff;padding:10px 18px;border-radius:10px;"
        f'text-decoration:none">{escape(t["action"])}</a></p>'
        f'<p style="color:#615E7D">{escape(expiry)}</p>'
        f'<p style="color:#615E7D">{escape(t["ignore"])}</p>'
        "</div>"
    )
    return EmailMessage(to=to, subject=t["subject"], text_body=text, html_body=html)

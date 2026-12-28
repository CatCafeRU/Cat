from flask import request, session


def language():
    return session.get("lang", "ru")


def select_language():
    if request.method == "GET" and request.args.get("lang") in ("ru", "en"):
        session["lang"] = request.args["lang"]


def t(ru, en):
    return en if language() == "en" else ru


def localized(record, field):
    if language() == "en":
        translation = getattr(record, field + "_en", None)
        if translation:
            return translation
    return getattr(record, field) or ""


def translations():
    return {"lang": language(), "t": t, "local": localized}

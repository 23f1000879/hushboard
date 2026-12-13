from django import template

from forum.models import SYMBOLS

register = template.Library()


@register.filter
def alias_symbol(alias):
    return SYMBOLS.get((alias or "").partition(" ")[0], "")

"""Telestick Agent's supported Hermes registrations."""
from pathlib import Path
import os
from .tools import send_sticker, send_sticker_batch, lookup_set, list_stickers
from .catalog import inbound_hook

def register(ctx):
    ctx.register_hook('pre_gateway_dispatch', inbound_hook(ctx))
    ctx.register_skill('telegram-sticker-reader', Path(__file__).parent / 'skills' / 'telegram-sticker-reader' / 'SKILL.md')
    string = {'type': 'string'}
    filters = {'set_name': string, 'emoji': string, 'file_unique_id': string}
    specs = [
        ('telegram_send_sticker', send_sticker, 'Send the exact full file_id, or one unambiguous catalog sticker. Explicit chat_id required.', {**filters, 'file_id':string, 'chat_id':string}, ['chat_id']),
        ('telegram_send_sticker_batch', send_sticker_batch, 'Send up to ten catalog stickers filtered by set and emojis. Stops on failure.', {'set_name':string,'emojis':{'type':'array','items':string},'count':{'type':'integer','minimum':1,'maximum':10},'chat_id':string}, ['chat_id']),
        ('telegram_lookup_sticker_set', lookup_set, 'Fetch getStickerSet using its exact short set_name and safely merge into the private catalog.', {'set_name':string}, ['set_name']),
        ('telegram_list_stickers', list_stickers, 'Find received/saved stickers by set_name, emoji or unique ID. Returns exact send IDs; do not print them in chat.', {**filters,'offset':{'type':'integer','minimum':0},'limit':{'type':'integer','minimum':1,'maximum':100}}, []),
    ]
    def bind(fn):
        def handler(args, **kwargs):
            return fn(args, catalog_path=ctx.get_config('catalog_path'))
        return handler
    for name, fn, description, properties, required in specs:
        options = {} if fn is list_stickers else {'check_fn': lambda: bool(os.getenv('TELEGRAM_BOT_TOKEN'))}
        ctx.register_tool(name=name, toolset='messaging', schema={'name':name,'description':description,'parameters':{'type':'object','properties':properties,'required':required,'additionalProperties':False}}, handler=bind(fn), **options)

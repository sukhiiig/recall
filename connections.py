import hashlib
from datetime import datetime, timezone


def date_label(value):
    if isinstance(value, (float, int)):
        try:
            return datetime.fromtimestamp(value, timezone.utc).date().isoformat()
        except (ValueError, OverflowError, OSError):
            return ''
    return value[:10] if isinstance(value, str) else ''


def chatgpt_messages(chat):
    mapping = chat.get('mapping')
    if not isinstance(mapping, dict):
        raise ValueError('Expected a ChatGPT conversation mapping.')
    # Follow the selected branch, avoiding alternate regenerated answers.
    node_id = chat.get('current_node')
    branch = []
    seen = set()
    while isinstance(node_id, str) and node_id in mapping and node_id not in seen:
        seen.add(node_id)
        node = mapping[node_id]
        if not isinstance(node, dict):
            break
        branch.append(node)
        node_id = node.get('parent')
    if not branch:
        raise ValueError('ChatGPT conversation has no selected branch.')
    for node in reversed(branch):
        message = node.get('message') or {}
        if not isinstance(message, dict):
            continue
        author = message.get('author') or {}
        content = message.get('content') or {}
        role = author.get('role') if isinstance(author, dict) else None
        if role not in ('user', 'assistant') or not isinstance(content, dict):
            continue
        if content.get('content_type') not in (None, 'text', 'multimodal_text'):
            continue
        parts = content.get('parts') or []
        if isinstance(parts, list):
            text = '\n'.join(part for part in parts if isinstance(part, str))
            yield role, text, message.get('create_time'), message.get('id') or node.get('id')


def claude_messages(chat):
    messages = chat.get('chat_messages')
    if not isinstance(messages, list):
        raise ValueError('Expected Claude chat_messages.')
    for message in messages:
        if not isinstance(message, dict):
            continue
        role = {'human': 'user', 'assistant': 'assistant'}.get(message.get('sender'))
        if not role:
            continue
        text = message.get('text')
        if not isinstance(text, str) or not text.strip():
            blocks = message.get('content') or []
            text = '\n'.join(block['text'] for block in blocks if isinstance(block, dict)
                             and block.get('type') == 'text' and isinstance(block.get('text'), str)) if isinstance(blocks, list) else ''
        yield role, text, message.get('created_at'), message.get('uuid')


def import_records(provider, chats):
    if provider not in ('chatgpt', 'claude') or not isinstance(chats, list) or not chats:
        raise ValueError('Choose ChatGPT or Claude and upload a nonempty conversation JSON array.')
    name = {'chatgpt': 'ChatGPT', 'claude': 'Claude'}[provider]
    parser = chatgpt_messages if provider == 'chatgpt' else claude_messages
    records = []
    for chat in chats:
        if not isinstance(chat, dict):
            raise ValueError('Invalid conversation record.')
        title = str(chat.get('title') or chat.get('name') or 'Untitled')[:110]
        chat_id = str(chat.get('id') or chat.get('uuid') or title)
        for role, text, date, message_id in parser(chat):
            text = text.strip()
            if not text:
                continue
            # Keep long messages searchable in manageable pieces.
            for offset in range(0, len(text), 4000):
                part = text[offset:offset + 4000]
                source = f'{name} | {title} | {role} | {date_label(date)} | part {offset // 4000 + 1}'
                identity = repr((provider, chat_id, message_id, role, offset, part))
                fingerprint = hashlib.sha256(identity.encode('utf-8')).hexdigest()
                records.append((part, source, fingerprint))
                if len(records) > 20000:
                    raise ValueError('Too many text chunks. Split the export into smaller JSON arrays.')
    if not records:
        raise ValueError('No supported text messages found in this export.')
    return records

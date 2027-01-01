import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text('utf8'))


def route(query):
    rules = read('routes/intents.yaml')
    if not re.search(rules['domain'], query, re.I) or re.search(rules['exclude'], query, re.I):
        return 'none'
    for intent, pattern in rules['intents'].items():
        if re.search(pattern, query, re.I):
            return intent
    return 'explain'


def evaluate():
    correct = rejected = 0
    for intent, examples in read('tests/routing.json').items():
        for query in examples:
            prediction = route(query)
            if prediction != intent:
                print(query, prediction, 'expected', intent)
            elif intent == 'none':
                rejected += 1
            else:
                correct += 1
    print(f'routing {correct}/30, unrelated rejected {rejected}/10')
    return int(correct < 28 or rejected != 10)

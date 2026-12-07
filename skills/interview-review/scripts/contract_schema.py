"""Standard-library checker for the documented output-schema.json subset.

This is not a general JSON Schema implementation. Tests reject schema keywords
not implemented here. No coercion or repair is performed.
"""
import math
import re


def matches_type(value, kind):
    return {
        'null': lambda: value is None,
        'boolean': lambda: isinstance(value, bool),
        'string': lambda: isinstance(value, str),
        'object': lambda: isinstance(value, dict),
        'array': lambda: isinstance(value, list),
        'number': lambda: (isinstance(value, (int, float)) and not isinstance(value, bool)
                           and (not isinstance(value, float) or math.isfinite(value))),
        'integer': lambda: isinstance(value, int) and not isinstance(value, bool),
    }[kind]()


def check(value, definition, schema, emit, path='$'):
    if '$ref' in definition:
        definition = schema['$defs'][definition['$ref'].removeprefix('#/$defs/')]
    types = definition.get('type', [])
    types = [types] if isinstance(types, str) else types
    if types and not any(matches_type(value, kind) for kind in types):
        emit(path, 'TYPE', 'expected ' + '/'.join(types))
        return
    if 'enum' in definition and value not in definition['enum']:
        emit(path, 'ENUM', 'value outside documented enumeration')
    if value is None:
        return
    if isinstance(value, str):
        try:
            value.encode('utf-8')
        except UnicodeEncodeError:
            emit(path, 'UNICODE', 'string contains an unpaired Unicode surrogate')
        if len(value.strip()) < definition.get('minLength', 0):
            emit(path, 'EMPTY_STRING', 'nonblank string required')
        if 'pattern' in definition and re.fullmatch(definition['pattern'], value) is None:
            emit(path, 'FORMAT', 'value does not match documented format')
    if isinstance(value, (float, int)) and not isinstance(value, bool):
        if 'minimum' in definition and value < definition['minimum']:
            emit(path, 'RANGE', 'below minimum')
        if 'maximum' in definition and value > definition['maximum']:
            emit(path, 'RANGE', 'above maximum')
    if isinstance(value, dict):
        props = definition.get('properties', {})
        for key in definition.get('required', []):
            if key not in value:
                emit(path+'.'+key, 'REQUIRED', 'missing required field '+key)
        for key, child in value.items():
            if key in props:
                check(child, props[key], schema, emit, path+'.'+key)
            elif definition.get('additionalProperties') is False:
                emit(path+'.'+key, 'UNKNOWN_FIELD', 'unsupported field; put legacy extras in extensions')
    if isinstance(value, list):
        if len(value) < definition.get('minItems', 0):
            emit(path, 'EMPTY_ARRAY', 'array has fewer than required items')
        for index, child in enumerate(value):
            if 'items' in definition:
                check(child, definition['items'], schema, emit, f'{path}[{index}]')

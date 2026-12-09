"""Strict JSON parsing for the local research HTTP boundary."""
import json

def object_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("Duplicate JSON field")
        result[key]=value
    return result

def nonfinite(value):
    raise ValueError("Non-finite JSON constant")

def read_object(raw):
    try:
        result=json.loads(raw.decode("utf-8"),object_pairs_hook=object_pairs,parse_constant=nonfinite)
    except UnicodeError as exc:
        raise ValueError("Expected UTF-8 JSON") from exc
    if not isinstance(result,dict):raise ValueError("Expected JSON object")
    return result

def content_length(headers,maximum):
    values=headers.get_all("Content-Length",[])
    if headers.get_all("Transfer-Encoding",[]) or len(values)!=1:
        raise ValueError("Ambiguous request framing")
    value=values[0]
    if not value.isascii() or not value.isdecimal() or len(value)>7:
        raise ValueError("Invalid request size")
    size=int(value)
    if not 1<=size<=maximum:raise ValueError("Invalid request size")
    return size

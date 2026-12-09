"""Strict JSON parsing for the local research HTTP boundary."""
import json
import math
from urllib.parse import urlsplit

def object_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("Duplicate JSON field")
        result[key]=value
    return result

def nonfinite(value):
    raise ValueError("Non-finite JSON constant")

def finite_float(value):
    number=float(value)
    if not math.isfinite(number):raise ValueError("Non-finite JSON number")
    return number

def request_target(target):
    # This is a loopback origin server, not an HTTP proxy. No absolute targets.
    if not isinstance(target,str) or not target.startswith("/") or target.startswith("//") or any(ord(c)<32 or ord(c)==127 for c in target) or "#" in target:
        raise ValueError("Expected an origin-form request target")
    result=urlsplit(target)
    if result.scheme or result.netloc or result.fragment:raise ValueError("Invalid request target")
    return result

def json_content_type(headers):
    values=headers.get_all("Content-Type",[])
    if len(values)!=1 or headers.get_content_type()!="application/json" or "," in values[0]:
        raise ValueError("Expected one JSON Content-Type header")
    # JSON bodies are always decoded as UTF-8; do not accept conflicting charset.
    params=headers.get_params(header="Content-Type") or []
    if any(k.lower()!="charset" or not isinstance(v,str) or v.lower()!="utf-8" for k,v in params[1:]) or len(params)>2:
        raise ValueError("Expected UTF-8 JSON content type")

def read_object(raw):
    try:
        result=json.loads(raw.decode("utf-8"),object_pairs_hook=object_pairs,parse_constant=nonfinite,parse_float=finite_float)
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

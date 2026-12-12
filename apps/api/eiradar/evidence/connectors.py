"""Candidate procurement contracts. External access requires a separate policy review."""

import http.client
import ipaddress
import json
import socket
import ssl
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from time import monotonic
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

from eiradar.evidence.normalize import Record

MAX_RESPONSE = 512 * 1024
TIMEOUT = 8.0
PAGE_SIZE = 10


class AcquisitionError(Exception):
    def __init__(self, code: str, *, retry: bool = False, delay: int = 0) -> None:
        super().__init__(code)
        self.code = code
        self.retry = retry
        self.delay = delay


@dataclass(frozen=True)
class Endpoint:
    source: str
    host: str
    path: str
    method: str


ENDPOINTS = {
    "pncp": Endpoint("pncp", "pncp.gov.br", "/api/consulta/v1/contratacoes/publicacao", "GET"),
    "ted": Endpoint("ted", "api.ted.europa.eu", "/v3/notices/search", "POST"),
    "find-a-tender": Endpoint(
        "find-a-tender", "www.find-tender.service.gov.uk", "/api/1.0/ocdsReleasePackages", "GET"
    ),
}


@dataclass(frozen=True)
class Window:
    start: date
    end: date

    def __post_init__(self) -> None:
        if self.end < self.start or (self.end - self.start).days > 6:
            raise ValueError("invalid_window")


@dataclass(frozen=True)
class Page:
    entries: list[Any]
    more: bool
    blocked_continuation: bool = False


def request_for(
    source: str, window: Window, page: int, page_size: int = PAGE_SIZE
) -> tuple[str, bytes | None]:
    endpoint = ENDPOINTS[source]
    if not 1 <= page <= 20 or not 1 <= page_size <= PAGE_SIZE:
        raise AcquisitionError("invalid_checkpoint")
    if source == "pncp":
        parameters = {
            "dataInicial": window.start.strftime("%Y%m%d"),
            "dataFinal": window.end.strftime("%Y%m%d"),
            # The pilot covers electronic pregão only.
            "codigoModalidadeContratacao": 6,
            "pagina": page,
            "tamanhoPagina": page_size,
        }
    elif source == "ted":
        query = (
            f"publication-date >= {window.start:%Y%m%d} AND publication-date <= {window.end:%Y%m%d}"
        )
        return endpoint.path, json.dumps(
            {
                "query": query,
                "page": page,
                "limit": page_size,
                "fields": ["publication-number", "publication-date", "notice-title"],
            }
        ).encode()
    else:
        parameters = {
            "updatedFrom": f"{window.start.isoformat()}T00:00:00Z",
            "updatedTo": f"{window.end.isoformat()}T23:59:59Z",
            "page": page,
            "limit": page_size,
        }
    return f"{endpoint.path}?{urlencode(parameters)}", None


def vetted_address(host: str) -> tuple[int, tuple[Any, ...]]:
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not addresses:
        raise AcquisitionError("dns_unavailable", retry=True)
    for family, _, _, _, address in addresses:
        ip = ipaddress.ip_address(address[0])
        if (
            family not in {socket.AF_INET, socket.AF_INET6}
            or not ip.is_global
            or ip.is_multicast
            or ip.is_reserved
            or (isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None)
        ):
            raise AcquisitionError("destination_rejected")
    family, _, _, _, address = addresses[0]
    return int(family), address


def fetch_page(source: str, window: Window, page: int, page_size: int = PAGE_SIZE) -> Page:
    """Connect to the vetted IP while verifying TLS for the fixed provider hostname."""
    endpoint = ENDPOINTS.get(source)
    if endpoint is None:
        raise AcquisitionError("unknown_connector")
    path, body = request_for(source, window, page, page_size)
    deadline = monotonic() + TIMEOUT
    connection = http.client.HTTPSConnection(endpoint.host, timeout=TIMEOUT)
    try:
        family, address = vetted_address(endpoint.host)
        with socket.socket(family, socket.SOCK_STREAM) as transport:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError
            transport.settimeout(remaining)
            transport.connect(address)
            with ssl.create_default_context().wrap_socket(
                transport, server_hostname=endpoint.host
            ) as tls:
                connection.sock = tls
                connection.request(
                    endpoint.method,
                    path,
                    body=body,
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                        "Content-Type": "application/json",
                        "Connection": "close",
                        "User-Agent": "EiRadar/0.2",
                    },
                )
                response = connection.getresponse()
                raw = read_response(response, deadline)
    except ssl.SSLError as error:
        raise AcquisitionError("tls_failed") from error
    except (TimeoutError, OSError, http.client.HTTPException) as error:
        raise AcquisitionError("transport_failed", retry=True) from error
    finally:
        connection.close()
    return parse_page(source, raw, page, page_size)


def read_response(response: http.client.HTTPResponse, deadline: float) -> bytes:
    if response.status == 429 or response.status >= 500:
        after = response.getheader("Retry-After") or ""
        # For date-based or excessive delays, pause this execution for manual review.
        if after and (
            not after.isascii() or not after.isdigit() or len(after) > 3 or int(after) > 300
        ):
            raise AcquisitionError("provider_retry_window")
        raise AcquisitionError(f"http_{response.status}", retry=True, delay=int(after or 0))
    if response.status != 200:
        raise AcquisitionError(f"http_{response.status}")
    if (
        response.getheader("Content-Encoding", "identity").lower() != "identity"
        or "json" not in response.getheader("Content-Type", "").lower()
    ):
        raise AcquisitionError("invalid_media_type")
    length = response.getheader("Content-Length")
    if length and (not length.isdecimal() or len(length) > 12 or int(length) > MAX_RESPONSE):
        raise AcquisitionError("response_too_large")
    chunks = bytearray()
    while len(chunks) <= MAX_RESPONSE:
        if monotonic() >= deadline:
            raise TimeoutError
        piece = response.read1(min(16384, MAX_RESPONSE + 1 - len(chunks)))
        if not piece:
            return bytes(chunks)
        chunks.extend(piece)
    raise AcquisitionError("response_too_large")


def parse_page(source: str, raw: bytes, page: int, page_size: int = PAGE_SIZE) -> Page:
    try:
        result = json.loads(raw, parse_float=Decimal)
        if not isinstance(result, dict):
            raise ValueError
        blocked = False
        if source == "pncp":
            items = result["data"]
            last = result["totalPaginas"]
            if type(last) is not int or last < 0:
                raise ValueError
            more = page < last
        elif source == "ted":
            items = result["notices"]
            total = result["totalNoticeCount"]
            if type(total) is not int or total < 0:
                raise ValueError
            more = page * page_size < total
        elif source == "find-a-tender":
            items = result["releases"]
            links = result.get("links") or {}
            next_page = links.get("next")
            # Preserve the first page without following provider-controlled URLs.
            blocked = next_page is not None
            more = blocked
        else:
            raise ValueError
        if not isinstance(items, list) or len(items) > page_size or (more and not items):
            raise ValueError
        return Page(items, more, blocked)
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as error:
        raise AcquisitionError("invalid_provider_response") from error


def optional_text(record: dict[str, Any], key: str) -> str | None:
    value = record.get(key)
    if value is not None and not isinstance(value, str):
        raise ValueError(key)
    return value


def publication(value: str | None) -> tuple[date | None, str | None]:
    if not value:
        return None, None
    if "T" not in value:
        return date.fromisoformat(value), None
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return stamp.date(), value if stamp.tzinfo else None


def pncp_reference(link: str | None) -> str | None:
    if not link:
        return None
    url = urlsplit(link)
    if (
        url.scheme == "https"
        and url.hostname == "pncp.gov.br"
        and url.username is None
        and url.port in (None, 443)
        and url.path not in ("", "/")
    ):
        return link
    # Third-party system URLs do not establish a canonical PNCP reference.
    return None


def normalize(source: str, data: Any) -> Record:
    if not isinstance(data, dict):
        raise ValueError("invalid_record")
    values: dict[str, Any]
    if source == "pncp":
        original = data["numeroControlePNCP"]
        title = optional_text(data, "objetoCompra")
        published, stamp = publication(optional_text(data, "dataPublicacaoPncp"))
        amounts = []
        for field, meaning in (
            ("valorTotalEstimado", "estimated"),
            ("valorTotalHomologado", "homologated"),
        ):
            if data.get(field) is not None:
                amounts.append({"meaning": meaning, "amount": data[field], "currency": "BRL"})
        values = {
            "origin_label": "PNCP",
            "original_id": original,
            "description": title,
            "country": "BR",
            "language": "pt-BR",
            "published_on": published,
            "original_timestamp": stamp,
            "amounts": amounts,
            "procurement_type": optional_text(data, "modalidadeNome"),
            "procurement_status": optional_text(data, "situacaoCompraNome"),
            "url": pncp_reference(optional_text(data, "linkSistemaOrigem")),
            "family_key": f"pncp:{original}",
        }
    elif source == "ted":
        original = data["publication-number"]
        if not isinstance(original, str):
            raise ValueError("invalid_identifier")
        title_map = data["notice-title"]
        if not isinstance(title_map, dict):
            raise ValueError("invalid_title")
        titles = (
            Record.clean_titles(title_map)
            if all(
                isinstance(key, str) and isinstance(value, str) for key, value in title_map.items()
            )
            else None
        )
        if not titles:
            raise ValueError("invalid_title")
        # Choose a discovery default without inferring the original language.
        title = next(
            (titles[key] for key in ("pt-br", "pt", "por", "en", "eng") if key in titles),
            next(iter(titles.values())) if len(titles) == 1 else None,
        )
        published, stamp = publication(optional_text(data, "publication-date"))
        values = {
            "origin_label": "TED",
            "original_id": original,
            "title": title,
            "localized_titles": title_map,
            "published_on": published,
            "original_timestamp": stamp,
            "url": f"https://ted.europa.eu/en/notice/-/detail/{quote(original, safe='')}",
        }
    elif source == "find-a-tender":
        original = data["id"]
        ocid = data["ocid"]
        if not isinstance(ocid, str):
            raise ValueError("invalid_ocid")
        tender = data.get("tender") or {}
        if not isinstance(tender, dict):
            raise ValueError("invalid_tender")
        published, stamp = publication(optional_text(data, "date"))
        amounts = []
        if isinstance(tender.get("value"), dict):
            amounts.append({"meaning": "estimated", **tender["value"]})
        for contract in data.get("contracts", []):
            if isinstance(contract, dict) and isinstance(contract.get("value"), dict):
                amounts.append(
                    {"meaning": "contract", **contract["value"], "contract_id": contract.get("id")}
                )
        values = {
            "origin_label": "Find a Tender",
            "original_id": f"{ocid}:{original}",
            "title": tender.get("title"),
            "description": tender.get("description"),
            "language": data.get("language"),
            "country": "GB",
            "published_on": published,
            "original_timestamp": stamp,
            "family_key": f"ocds:{ocid}",
            "amounts": amounts,
            "procurement_status": tender.get("status"),
            "procurement_type": tender.get("procurementMethod"),
        }
    else:
        raise ValueError("unknown_connector")
    return Record.model_validate({**values, "kind": "third_party_claim"})

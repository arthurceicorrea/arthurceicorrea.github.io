"""Planted on purpose, for the round trip of stage H (ADR 20). Never merge.

CodeQL's py/insecure-protocol: a TLS context that allows TLS 1.0.
"""

import ssl

context = ssl.SSLContext(ssl.PROTOCOL_TLSv1)

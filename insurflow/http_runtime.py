"""Bounded connection admission for the loopback research workspace."""
from http.server import ThreadingHTTPServer
from threading import BoundedSemaphore,Lock
import socket

_BUSY=(b"HTTP/1.0 503 Service Unavailable\r\n"
       b"Content-Type: application/json\r\n"
       b"Content-Length: 39\r\n"
       b"Retry-After: 2\r\nConnection: close\r\n"
       b"Cache-Control: no-store\r\n"
       b"X-Content-Type-Options: nosniff\r\n\r\n"
       b'{"error":"Connection capacity reached"}')

class BoundedHTTPServer(ThreadingHTTPServer):
    """Reject excess connections before starting a handler thread.

    Socket timeout is an inactivity bound, not an absolute request deadline.
    Admission is connection-wide; there is no reserved lane for read requests.
    """
    daemon_threads=False
    request_queue_size=32
    def __init__(self,address,handler,*,connection_limit=24,idle_timeout=5):
        if type(connection_limit) is not int or not 2<=connection_limit<=64:
            raise ValueError("Connection limit must be 2..64")
        if type(idle_timeout) not in (int,float) or not .1<=idle_timeout<=30:
            raise ValueError("Idle timeout must be 0.1..30 seconds")
        self.connection_limit=connection_limit
        self.idle_timeout=idle_timeout
        self._slots=BoundedSemaphore(connection_limit)
        self._lock=Lock()
        self._active=self._peak=self._admitted=self._rejected=0
        super().__init__(address,handler)
    def connection_stats(self):
        with self._lock:
            return {"limit":self.connection_limit,"active":self._active,"peak":self._peak,
                    "admitted":self._admitted,"rejected":self._rejected}
    def get_request(self):
        sock,addr=super().get_request()
        try:sock.settimeout(self.idle_timeout)
        except BaseException:
            sock.close()
            raise
        return sock,addr
    def process_request(self,request,client_address):
        if not self._slots.acquire(blocking=False):
            with self._lock:self._rejected+=1
            try:
                request.settimeout(.1)
                request.sendall(_BUSY)
            except OSError:pass
            finally:self.shutdown_request(request)
            return
        with self._lock:
            self._active+=1;self._admitted+=1;self._peak=max(self._peak,self._active)
        try:super().process_request(request,client_address)
        except BaseException:
            self._release()
            raise
    def _release(self):
        with self._lock:self._active-=1
        self._slots.release()
    def process_request_thread(self,request,client_address):
        try:super().process_request_thread(request,client_address)
        finally:self._release()

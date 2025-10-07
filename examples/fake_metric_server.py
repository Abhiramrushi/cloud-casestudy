# Simple fake metric server used for local testing
from http.server import BaseHTTPRequestHandler, HTTPServer
import random
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        rps = random.choice([20, 50, 120, 200, 350, 480])
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(str(rps).encode())

if __name__ == '__main__':
    server = HTTPServer(('0.0.0.0', 9000), Handler)
    print('Fake metric server running on http://localhost:9000/metric')
    server.serve_forever()

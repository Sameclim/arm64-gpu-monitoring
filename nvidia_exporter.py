import subprocess
import time
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

def get_nvidia_metrics():
    try:
        # Execute nvidia-smi to get metrics
        output = subprocess.check_output(["nvidia-smi", "--query-gpu=utilization.gpu,utilization.memory,temperature.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"], encoding='utf-8')
        lines = output.strip().split('\n')
        
        metrics = []
        for i, line in enumerate(lines):
            parts = [p.strip() for p in line.split(',')]
            if len(parts) == 5:
                gpu_id = str(i)
                gpu_util = parts[0]
                mem_util = parts[1]
                temp = parts[2]
                mem_used = parts[3]
                mem_total = parts[4]
                
                # Clean up any potentially non-numeric chars from nvidia-smi output
                def clean(val):
                    res = re.sub(r'[^\d.]', '', val)
                    return res if res else "0"

                metrics.append(f'nvidia_gpu_utilization{{gpu="{gpu_id}"}} {clean(gpu_util)}')
                metrics.append(f'nvidia_gpu_memory_utilization{{gpu="{gpu_id}"}} {clean(mem_util)}')
                metrics.append(f'nvidia_gpu_temperature{{gpu="{gpu_id}"}} {clean(temp)}')
                metrics.append(f'nvidia_gpu_memory_used_mib{{gpu="{gpu_id}"}} {clean(mem_used)}')
                metrics.append(f'nvidia_gpu_memory_total_mib{{gpu="{gpu_id}"}} {clean(mem_total)}')
        return "\n".join(metrics) + "\n"
    except Exception as e:
        return f"# Error collecting metrics: {str(e)}\n"

class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/metrics':
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            metrics = get_nvidia_metrics()
            self.wfile.write(metrics.encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        return 

def run(server_class=HTTPServer, handler_class=MetricsHandler, port=9400):
    server_address = ('', port)
    httpd = server_class(server_address, handler_class)
    print(f"Starting NVIDIA Exporter on port {port}...")
    httpd.serve_forever()

if __name__ == '__main__':
    run()

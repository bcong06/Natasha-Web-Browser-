import socket
import ssl
import urllib.parse
import time


cache = {}



# Here, we are creating the url.py file which will contain all
# functions and objects needed to communicate with other computers
# via telnet.


class URL:


    
        
    def __init__(self, url):
        self.url = url
        
        self.host = None 
        self.port = None

        if url.startswith("data:"):
            self.scheme = "data"
            self.source = False
            self.mimetype, self.path = url[len("data:"):].split(",", 1)
            return

        self.scheme, url = url.split("://", 1) 
        print("SCHEME:", self.scheme, "URL:", repr(url))
        assert self.scheme in ["http", "https", "file", "data", "view-source"]
        
        if self.scheme == "view-source":
            self.source = True
            self.scheme, url = url.split("://", 1)
            assert self.scheme in ["http", "https"]
    
            if "/" not in url:
                url = url + "/"
            self.host, url = url.split("/", 1)
            self.path = "/" + url
    
            if self.scheme == "http":
                self.port = 80
            elif self.scheme == "https":
                self.port = 443
    
            if ":" in self.host:
                self.host, port = self.host.split(":", 1)
                self.port = int(port)
        
        elif self.scheme == "data":
            self.source = False
            self.mimetype, self.path = url.split(",", 1)
        
        elif self.scheme == "file":
            self.source = False
            self.path = url
            if len(self.path) > 2 and self.path[0] == "/" and self.path[2] == ":":
                self.path = self.path[1:]

        else:  # http / https
            self.source = False
            if "/" not in url:
                url = url + "/"
            self.host, url = url.split("/", 1)
            self.path = "/" + url

        
        #Here we deem which scheme( http or https) is being used do we can map to the right port
            if self.scheme == "http":
                self.port = 80
            elif self.scheme == "https":
                self.port = 443

        #This is for the case a webpage uses a custom port (as specified by putting a colon behind the host name)
            if ":" in self.host:
                self.host, port = self.host.split(":", 1)
                self.port = int(port)


    #The request() method is where we create the socket and connect to the designated server,
    #and make the 'request' to download the webpage we want.

        
        
        
    def request(self):
        if self.scheme == "data":
            
            return urllib.parse.unquote(self.path)

        if self.scheme == "file":
            with open(self.path, "rb") as f:
                return f.read().decode("utf8")

        if self.url in cache:
            body, expires = cache[self.url]
            if expires == "never" or time.time() < expires:
                print("Loading from cache!")
                return body



        s = socket.socket(
            family=socket.AF_INET,
            type=socket.SOCK_STREAM,
            proto=socket.IPPROTO_TCP,
        )

        #Here we connect to the host and the port (Port 80 for http, and port 443 for https)
        s.connect ((self.host , self.port))
        if self.scheme == "https":
            ctx = ssl.create_default_context()
            s = ctx.wrap_socket(s, server_hostname=self.host)

        
        #This is the chunk that sends the requests
        request = "GET {} HTTP/1.1\r\n".format(self.path)
        headers = {
            "Host": self.host,
            "Connection": "close",
            "User-Agent": "MySimpleBrowser/1.0",
        }
        for name, value in headers.items():
            request += "{}: {}\r\n".format(name, value)
        
        request += "\r\n"
        
        s.send(request.encode("utf8"))

       
        #Here we read the server's response
        response = s.makefile("r", encoding="utf8", newline="\r\n")

        #And here we split the response. The first line is the status line
        statusline = response.readline()
        version, status, explanation = statusline.split(" ", 2)

        #Next, come the headers
        response_headers = {}
        while True:
            line = response.readline()
            if line == "\r\n": 
                break
            header, value = line.split(":", 1)
            response_headers[header.casefold()] = value.strip()

        assert "transfer-encoding" not in response_headers
        assert "content-encoding" not in response_headers

        #FInally, we get everything after the headers i.e the sent data
        content = response.read()
        s.close()

        should_cache = False
        expires = "never"

        cc = response_headers.get("cache-control", "")

        if cc == "no-store":
            should_cache = False
        elif cc.startswith("max-age="):
            try:
                seconds = int(cc.split("=")[1])
                expires = time.time() + seconds
                should_cache = True
            except ValueError:
                should_cache = False
        elif cc == "":
            # No Cache-Control header at all: safe to cache indefinitely
            should_cache = True
        else:
            # Any other Cache-Control value we don't understand: don't risk it
            should_cache = False

        # Only cache successful GET responses that passed the checks above
        if should_cache and status == "200":
            cache[self.url] = (body := content, expires)

        #Finally, we display the body
        return content

 
 
#Here, the show() function will take the webpage's HTML  and print all the text, but not the tags(Will be changed later).
def show(body):
    i = 0
    in_tag = False
    while i < len(body):
        # Handle entities BEFORE checking for tag brackets,
        # but only when we're printing text (not inside a tag)
        if not in_tag and body[i:i+4] == "&lt;":
            print("<", end="")
            i += 4
        elif not in_tag and body[i:i+4] == "&gt;":
            print(">", end="")
            i += 4
        elif body[i] == "<":
            in_tag = True
            i += 1
        elif body[i] == ">":
            in_tag = False
            i += 1
        else:
            print(body[i], end="")
            i += 1


#This will load the webpage.
def load(url):
    body = url.request()
    if url.source:
        print(body)
    else:
        show(body)

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        url_str = sys.argv[1]
    else:
        # Change this to a real file on your computer(rmb to change)
        url_str = r"file:///C:/Users/User/Desktop/A test directory/index.html"
    
    load(URL(url_str))
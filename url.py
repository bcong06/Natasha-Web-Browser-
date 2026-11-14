import socket
import ssl



# Here, we are creating the url.py file which will contain all
# functions and objects needed to communicate with other computers
# via telnet.


class URL:

    #The request() method is where we parse the host name  and path from the url,
    # create the socket and connect to the designated server,
    #and make the 'request' to download the webpage we want.

    
        
    def __init__(self, url):
        self.scheme, url = url.split("://", 1)
        assert self.scheme in ["http", "https", "file"]
        
        if self.scheme != "file":
            if "/" not in url:
                url = url + "/"
            self.host, url = url.split("/", 1)
            self.path = "/" + url

        
        #HEre we deem which scheme( http or https) is being used do we can map to the right port
            if self.scheme == "http":
                self.port = 80
            elif self.scheme == "https":
                self.port = 443

        #This is for the case a webpage uses a custom port (as specified by putting a colon behind the host name)
            if ":" in self.host:
                self.host, port = self.host.split(":", 1)
                self.port = int(port)
        else:
            self.path = url
            if len(self.path) > 2 and self.path[0] == "/" and self.path[2] == ":":
                self.path = self.path[1:]


    #The request() method is where we create the socket and connect to the designated server,
    #and make the 'request' to download the webpage we want.

        
        
        
    def request(self):
        if self.scheme == "file":
            with open(self.path, "rb") as f:
                return f.read().decode("utf8")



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

        #Finally, we display the body
        return content

 
 
#Here, the show() function will take the webpage's HTML  and print all the text, but not the tags(Will be changed later).
def show(body):
    in_tag = False
    for c in body:
        if c == "<":
            in_tag = True
        elif c == ">":
            in_tag = False
        elif not in_tag:
            print(c, end="")


#This will load the webpage.
def load(url):
    body = url.request()
    show(body)

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        url_str = sys.argv[1]
    else:
        # Change this to a real file on your computer(rmb to change)
        url_str = "file:///home/yourname/test.html" 
    
    load(URL(url_str))
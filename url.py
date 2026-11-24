import socket
import ssl
import urllib.parse
import time
import tkinter
import os
import sys
import tkinter.font


cache = {}
sockets = {}
FONTS = {}

WIDTH , HEIGHT = 800 , 600
HSTEP, VSTEP = 13, 18
SCROLL_STEP = 100
EMOJI_WIDTH , EMOJI_HEIGHT = 16 , 16

EMOJI_MAP = {
    "😀": "grinning.png",

}

def is_emoji(char):
    """Check if the character is in our known emoji map."""
    return char in EMOJI_MAP

def get_emoji_filename(char):
    """Return the filename for the emoji, or None."""
    return EMOJI_MAP.get(char)



# Here, we are creating the url.py file which will contain all
# functions and objects needed to communicate with other computers
# via telnet.


class URL:


    
        
    def __init__(self, url):
        self.url = url
        self.redirect_target = None

        if url == "about:blank":
            self.scheme = "about"
            self.path = ""
            self.source = False
            return

        
        
        self.host = None 
        self.port = None

        if url.startswith("redirect:"):
            self.redirect_target = url[9:]
            return

        if url.startswith("data:"):
            self.scheme = "data"
            self.source = False
            self.mimetype, self.path = url[len("data:"):].split(",", 1)
            return


        if url.startswith("view-source:"):
            self.source = True
            inner = url[len("view-source:"):]
            self.scheme, rest = inner.split("://", 1)
            assert self.scheme in ["http", "https"]

            if "/" not in rest:
                rest = rest + "/"
            
            self.host, path = rest.split("/", 1)
            self.path = "/" + path

            if self.scheme == "http":
                self.port = 80
            elif self.scheme == "https":
                self.port = 443

            if ":" in self.host:
                self.host, port = self.host.split(":", 1)
                self.port = int(port)
            return

        self.scheme, url = url.split("://", 1) 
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

        
        
        
    def request(self, depth = 0):
        if self.scheme == "about":
            return "" 

        if depth > 10:
            raise Exception("Too many redirects")

        key = None 
        
        # Handle redirect scheme
        if self.redirect_target:
            new_url = URL(self.redirect_target)
            return new_url.request(depth + 1)

        try:
            if self.scheme == "data":
                
                return urllib.parse.unquote(self.path)

            if self.scheme == "file":
                self.path = urllib.parse.unquote(self.path)
                with open(self.path, "rb") as f:
                    return f.read().decode("utf8")

            if self.url in cache:
                body, expires = cache[self.url]
                if expires == "never" or time.time() < expires:
                    print("Loading from cache!")
                    return body


            key = (self.host, self.port)
            if key in sockets:
                s, response = sockets[key]
            else:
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
                response = s.makefile("rb", newline=b"\r\n")
                sockets[key] = (s, response)

            
            #This is the chunk that sends the requests
            request = "GET {} HTTP/1.1\r\n".format(self.path)

            host_header = self.host
            if (self.scheme == "http" and self.port != 80) or \
            (self.scheme == "https" and self.port != 443):
                host_header = "{}:{}".format(self.host, self.port)
            
            

            headers = {
                "Host": self.host,
                "Connection": "keep-alive",
                "User-Agent": "MySimpleBrowser/1.0",
            }
            for name, value in headers.items():
                request += "{}: {}\r\n".format(name, value)
            
            request += "\r\n"
            
            s.send(request.encode("utf8"))

        
            #Here we read the server's response
            

            #And here we split the response. The first line is the status line
            statusline = response.readline().decode("utf8")
            version, status, explanation = statusline.split(" ", 2)

            
            #Next, come the headers
            response_headers = {}
            while True:
                line = response.readline().decode("utf8")
                if line == "\r\n": 
                    break
                header, value = line.split(":", 1)
                response_headers[header.casefold()] = value.strip()

            if status.startswith("3"):
                s.close()
                sockets.pop((self.host, self.port), None)

                location = response_headers["location"]
                if location.startswith("/"):
                    location = "{}://{}{}".format(self.scheme, self.host, location)

                return URL("redirect" + ":" + location).request(depth + 1)


            is_gzip = response_headers.get("content-encoding", "") == "gzip"
            is_chunked = response_headers.get("transfer-encoding", "") == "chunked"

            #FInally, we get everything after the headers i.e the sent data
            body_bytes = b""

            if is_chunked:
                while True:
        # Read hex size line (bytes!)
                    size_line = response.readline().strip()
                    if not size_line: 
                        continue
        
        # Parse hex string to int
                  
                    chunk_size = int(size_line.split(b";")[0], 16)
        
                    if chunk_size == 0:
                        response.readline() # consume trailing \r\n
                        break
            
                    body_bytes += response.read(chunk_size)
                    response.readline()     # consume trailing \r\n after chunk data
            else:
    # Original logic for non-chunked (Content-Length)
                length = int(response_headers.get("content-length", 0))
                while len(body_bytes) < length:
                    chunk = response.read(length - len(body_bytes))
                    if not chunk: break
                    body_bytes += chunk
            if is_gzip:
                import gzip
                body_bytes = gzip.decompress(body_bytes)

            content = body_bytes.decode("utf8")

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
        except Exception:
            sockets.pop(key, None)
            raise



 
 
#Here, the show() function will take the webpage's HTML  and print all the text, but not the tags(Will be changed later).
def lex(body):
    # Decode HTML entities first
    body = urllib.parse.unquote(body)  # This handles %XX encoding
    
    # You can also replace common entities manually:
    body = body.replace("&lt;", "<")
    body = body.replace("&gt;", ">")
    body = body.replace("&amp;", "&")
    body = body.replace("&quot;", '"')
    
    out = []
    buffer = ""
    in_tag = False
    for c in body:
        if c == "<":
            in_tag = True
            if buffer: out.append(Text(buffer))
            buffer = ""
        elif c == ">":
            in_tag = False
            out.append(Tag(buffer))
            buffer = ""
        else:
            buffer += c
    if not in_tag and buffer:
        out.append(Text(buffer))
    return out
class Browser:
    def __init__(self,use_rtl = False):
        self.window = tkinter.Tk()
        screen_width = self.window.winfo_screenwidth()
        screen_height = self.window.winfo_screenheight()
        x = (screen_width - screen_width) // 2
        y = (screen_height - screen_height) // 2
        self.window.geometry(f"{screen_width}x{screen_height}")
        self.window.attributes("-fullscreen", True)
        self.original_geometry = "800x600" 
        self.window.title("Natasha")
        self.canvas = tkinter.Canvas(
            self.window, 
            width=WIDTH,
            height=HEIGHT
            )
        self.canvas.pack(fill='x', expand=True)
        self.window.bind("<Configure>", self.resize)
        self.scroll = 0
        self.is_scrolling_with_bar = False
        
        self.window.bind("<Down>", self.scrolldown)
        
        self.window.bind("<Up>", self.scrollup)
        
        if sys.platform.startswith("win") or sys.platform == "darwin":
            self.window.bind("<MouseWheel>", self.mousewheel)
        
        elif sys.platform.startswith("linux"):
            self.window.bind("<Button-4>", self.mousewheel_linux_up)
            self.window.bind("<Button-5>", self.mousewheel_linux_down)

        self.window.bind("<Button-1>", self.scrollclick)

        self.window.bind("<B1-Motion>", self.scrolldrag)

        self.window.bind("<ButtonRelease-1>", self.release_scroll)

        self.use_rtl = use_rtl

        self.original_geometry = self.window.geometry()
        self.window.bind("<F11>", self.toggle_fullscreen)

    def scrolldrag(self, e):
        # If the user is dragging the scrollbar
        if self.is_scrolling_with_bar:
            # Calculate how far the mouse moved vertically
            # Note: We adjust by self.scroll to keep it smooth
            delta = e.y - self.last_y
            self.scroll += delta # Scroll opposite to mouse drag
            self.last_y = e.y
            
            # Clamp scroll
            if self.scroll < 0: self.scroll = 0
            if self.scroll > self.content_height - HEIGHT: 
                self.scroll = self.content_height - HEIGHT
                
            self.draw()

    def scrollclick(self, e):
        if self.content_height <= HEIGHT:
            return # Don't scroll if no scrollbar exists
            
        bar_width = 15
        bar_x = WIDTH - bar_width
        
        if e.x >= bar_x:
            self.is_scrolling_with_bar = True
            self.last_y = e.y
        # Check if the user clicked on the scrollbar bar area
        
            
            # Optional: If they clicked the bar itself (not the thumb), 
            # jump the scroll down/up by one screen
            bar_height = max(20, (HEIGHT / self.content_height) * HEIGHT)
            scroll_ratio = self.scroll / (self.content_height - HEIGHT)
            bar_y = scroll_ratio * (HEIGHT - bar_height)
            
            # Clicked below thumb? Scroll down
            if e.y > bar_y + bar_height:
                self.scroll += HEIGHT
            # Clicked above thumb? Scroll up
            elif e.y < bar_y:
                self.scroll -= HEIGHT
                
            # Clamp
            if self.scroll < 0: self.scroll = 0
            if self.scroll > self.content_height - HEIGHT: 
                self.scroll = self.content_height - HEIGHT
            
            self.draw()

    # We also need to stop dragging when the mouse is released
    def release_scroll(self, e):
        self.is_scrolling_with_bar = False

        


    def load(self, url):
        try:
            if url == "about:blank":
                self.current_url = URL("about:blank")
            else:
                self.current_url = URL(url)

            body = self.current_url.request()   # ← URL object, not the raw string
            tokens = lex(body)
            self.display_list = Layout(tokens, use_rtl=self.use_rtl).display_list
            self.tokens = tokens

            if self.display_list:
                last_y = self.display_list[-1][1]
                self.content_height = last_y + VSTEP
            else:
                self.content_height = 0
        except Exception as e:
            print(f"Error loading {url}: {e}")
            print("Falling back to about:blank")
            self.current_url = URL("about:blank")
            body = self.current_url.request()
            tokens = lex(body)
            self.display_list = Layout(tokens, use_rtl=self.use_rtl).display_list
            self.tokens = tokens
            self.content_height = 0

        self.draw()

    def draw(self):
        # 1. Clear the canvas
        self.canvas.delete("all")
        
        # 2. Initialize the image cache if it doesn't exist
        if not hasattr(self, 'images'):
            self.images = {}
        
        # 3. Render Text and Emojis
        for item in self.display_list:
            # Unpack the tuple: (x, y, type, data)
            x, y, type, data, font = item
            
            # Calculate the screen Y position (accounting for scroll)
            screen_y = y - self.scroll
            
            # Optimization: Skip items that are completely off-screen
        
            
            if screen_y > HEIGHT: continue
            if screen_y + VSTEP < 0: continue # Use VSTEP as a rough height for the check

            
            
            if type == "text":
                # Draw normal text
                self.canvas.create_text(x, screen_y, text=data, font = font, anchor = 'nw')
            elif type == "image":
                # Draw Emoji Image
                filename = data
                
                # Load the image if we haven't already
                if filename not in self.images:
                    try:
                        # anchor="nw" means "North-West" (top-left corner)
                        self.images[filename] = tkinter.PhotoImage(file=filename)
                    except Exception as e:
                        print(f"Could not load image {filename}: {e}")
                        continue # Skip this emoji if the file is missing
                
                # Draw the image using the cached PhotoImage
                self.canvas.create_image(x, screen_y, image=self.images[filename], anchor="nw")
        
        # 4. Draw the Scrollbar (only if content is taller than the screen)
        if self.content_height > HEIGHT:
            bar_width = 15
            bar_x = WIDTH - bar_width
            
            # The height of the scrollbar thumb
            bar_height = max(20, (HEIGHT / self.content_height) * HEIGHT)
            
            # The position of the scrollbar thumb
            scroll_ratio = self.scroll / (self.content_height - HEIGHT)
            bar_y = scroll_ratio * (HEIGHT - bar_height)
            
            # Draw the blue rectangle
            self.canvas.create_rectangle(
                bar_x, bar_y, 
                bar_x + bar_width, bar_y + bar_height, 
                fill="blue", outline="blue"
            )
    
    def scrolldown(self, e):
        self.scroll += SCROLL_STEP
        self.draw()

    def scrollup(self, e):
        if self.scroll > 0:
            self.scroll -= SCROLL_STEP
            self.scroll = max(0, self.scroll) 
            self.draw()
    
    def mousewheel(self, e):
        notches = int(e.delta / 120)
        self.scroll -= notches * SCROLL_STEP

        if self.scroll < 0:
            self.scroll = 0
            
        self.draw()
    
    def mousewheel_linux_up(self, e):
        if self.scroll > 0:
            self.scroll -= SCROLL_STEP
            self.draw()
    
    def mousewheel_linux_down(self, e):
        self.scroll += SCROLL_STEP
        self.draw()
    
    def resize(self, e):
        self.width = e.width
        self.height = e.height
        
        global WIDTH
        WIDTH = self.width
        self.canvas.config(width=e.width, height=e.height)
        
        # Re-layout using the stored tokens
        if hasattr(self, 'tokens'):
            self.display_list = Layout(self.tokens, use_rtl=self.use_rtl).display_list
        
        self.draw()
    
    def toggle_fullscreen(self, e):
        if self.window.attributes("-fullscreen"):
            self.window.attributes("-fullscreen", False)
            self.window.geometry("800x600")
        else:
            self.original_geometry = self.window.geometry()
            self.window.attributes("-fullscreen", True)
        
        # Re-layout
        if hasattr(self, 'tokens'):
            self.display_list = Layout(self.tokens, use_rtl=self.use_rtl).display_list
        
        self.draw()

class Text:
    def __init__(self, text):
        self.text = text

class Tag:
    def __init__(self, tag):
        self.tag = tag

def get_font(size, weight, style):
    key = (size, weight, style)
    if key not in FONTS:
        font = tkinter.font.Font(size=size, weight=weight,
            slant=style)
        label = tkinter.Label(font=font)
        FONTS[key] = (font, label)
    return FONTS[key][0]

class Layout:
    def __init__(self, tokens, use_rtl=False):
        self.display_list = []
        self.tokens = tokens
        self.use_rtl = use_rtl

        
        
        # Initialize state variables as instance attributes
        self.cursor_x = WIDTH - HSTEP if use_rtl else HSTEP
        self.cursor_y = VSTEP
        self.weight = "normal"
        self.style = "roman"
        self.size = 12

        self.line = []
        
        # Loop over all tokens
        for tok in tokens:
            self.token(tok)
        
        self.flush()

    def token(self, tok):
        if isinstance(tok, Text):
            for word in tok.text.split():
                self.word(word)
        elif isinstance(tok, Tag):
            if tok.tag == "i":
                self.style = "italic"
            elif tok.tag == "/i":
                self.style = "roman"
            elif tok.tag == "b":
                self.weight = "bold"
            elif tok.tag == "/b":
                self.weight = "normal"
            elif tok.tag == "small":
                self.size -= 2
            elif tok.tag == "/small":
                self.size += 2
            elif tok.tag == "big":
                self.size += 4
            elif tok.tag == "/big":
                self.size -= 4
            elif tok.tag == "/p":
                self.flush()
                self.cursor_y += VSTEP

    def word(self, word):
        font = get_font(self.size, self.weight, self.style)
        w = font.measure(word)
        space_w = font.measure(" ")
    
        # Check if word fits on the current line
        if self.use_rtl:
            if self.cursor_x - w - space_w < 0:
                self.flush()          # ← Flushes old line, resets cursor_y AND cursor_x
        else:
            if self.cursor_x + w + space_w > WIDTH - HSTEP:
                self.flush()          # ← Same thing
    
    # Add to BUFFER (not display_list) — no y yet!
        self.line.append((self.cursor_x, word, font))
    
    # Move cursor
        if self.use_rtl:
            self.cursor_x -= w + space_w
        else:
            self.cursor_x += w + space_w

    def flush(self):
        if not self.line:
            return
        
        # Get metrics for all words in the current line
        metrics = [font.metrics() for x, word, font in self.line]
        max_ascent = max([m["ascent"] for m in metrics])
        max_descent = max([m["descent"] for m in metrics])
        
        # Calculate the baseline
        baseline = self.cursor_y + 1.25 * max_ascent
        
        # Move words from buffer to display list with correct Y
        for x, word, font in self.line:
            y = baseline - font.metrics("ascent")
            self.display_list.append((x, y, "text", word, font))
        
        # Update cursor_y to move past this line
        self.cursor_y = baseline + 1.25 * max_descent
        
        # Reset the line buffer and x cursor
        self.line = []
        self.cursor_x = WIDTH - HSTEP if self.use_rtl else HSTEP









#if __name__ == "__main__":
    #import sys
    #if len(sys.argv) > 1:
        #url_str = sys.argv[1]
    #else:
        # Change this to a real file on your computer(rmb to change)
        #url_str = r"https://browser.engineering/"
    #load(URL(url_str))

if __name__ == "__main__":
    use_rtl = "--rtl" in sys.argv
    sys.argv = [arg for arg in sys.argv if arg != "--rtl"]
    if len(sys.argv) > 1:
        Browser(use_rtl=use_rtl).load(sys.argv[1])
    else:
        print("Usage: python url.py <url> [--rtl]")

    
    tkinter.mainloop()





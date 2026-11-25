import socket
import ssl
import urllib.parse
import time
import tkinter
import os
import sys
import tkinter.font
import re


cache = {}
sockets = {}
FONTS = {}

WIDTH , HEIGHT = 800 , 600
HSTEP, VSTEP = 13, 18
SCROLL_STEP = 100
EMOJI_WIDTH , EMOJI_HEIGHT = 16 , 16
SOFT_HYPHEN = "\u00AD"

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
    in_pre = False
    for c in body:
        if c == "<":
            in_tag = True
            if buffer: 
                out.append(Text(buffer,preserve_ws=in_pre))
            buffer = ""
        elif c == ">":
            in_tag = False
            # Parse the tag
            tag_content = buffer.strip()
            if tag_content:
                if tag_content.lower().startswith("pre"):
                    in_pre = True
                elif tag_content.lower() == "/pre":
                    in_pre = False
                out.append(Tag(tag_content))
            buffer = ""
        else:
            buffer += c
    if not in_tag and buffer:
        out.append(Text(buffer,preserve_ws=in_pre))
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
    def __init__(self, text, preserve_ws = False):
        self.text = text
        self.preserve_ws = preserve_ws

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

def get_mono_font(size, weight, style):
        key = ("mono", size, weight, style)
        if key not in FONTS:
            font = tkinter.font.Font(family="Courier New", size=size,
            weight=weight, slant=style)
            label = tkinter.Label(font=font)
            FONTS[key] = (font, label)
        return FONTS[key][0]


def has_class(tag_content, cls):
    match = re.search(r'class\s*=\s*["\']([^"\']*)["\']', tag_content, re.IGNORECASE)
    if not match:
        return False
    classes = match.group(1).split()
    return cls in classes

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

        self.is_title = False
        self.superscript = False
        self.small_caps = False
        self.in_pre = False
        
        # Loop over all tokens
        for tok in tokens:
            self.token(tok)
        
        self.flush()

    def token(self, tok):
        if isinstance(tok, Text):
            if tok.preserve_ws:
                self.pre_text(tok.text)
            else:
                for word in tok.text.split():
                    self.word(word)
        elif isinstance(tok, Tag):
            tag_content = tok.tag.lower()

            if tag_content.startswith("h1") and has_class(tok.tag, "title"):
                self.is_title = True
            elif tok.tag == "/h1":
                self.flush()
                self.cursor_y += VSTEP * 2
                self.is_title = False
            elif tok.tag == "i":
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
            elif tok.tag == "p":
                pass
            elif tok.tag == "/p":
                self.flush()
                self.cursor_y += VSTEP * 2
            elif tok.tag == "sup":
                self.size = self.size // 2
                self.superscript = True
            elif tok.tag == "/sup":
                self.size = 12  
                self.superscript = False
            elif tok.tag == "abbr":
                self.small_caps = True
            elif tok.tag == "/abbr":
                self.small_caps = False
            elif tag_content.startswith("pre"):
                self.flush()
                self.in_pre = True
            elif tag_content == "/pre":
                self.flush()
                self.cursor_x = WIDTH - HSTEP if self.use_rtl else HSTEP
                self.cursor_y += VSTEP * 2
                self.in_pre = False

                

    def word(self, word):
        if self.small_caps:
            self.word_small_caps(word)
            return
        
        clean_word = word.replace(SOFT_HYPHEN, "")

        font = get_font(self.size, self.weight, self.style)
        w = font.measure(word)
        space_w = font.measure(" ")
        
    
        # Check if word fits on the current line
        if self.use_rtl:
            if self.cursor_x - w - space_w < 0:
                if SOFT_HYPHEN in word:
                    self.hyphenate_word(word, font, space_w)
                    return # We handled it, don't proceed to append
                else:
                    self.flush()           # ← Flushes old line, resets cursor_y AND cursor_x
        else:
            if self.cursor_x + w + space_w > WIDTH - HSTEP:
                if SOFT_HYPHEN in word:
                    self.hyphenate_word(word, font, space_w)
                    return
                else:
                    self.flush()         

        if self.is_title:
            if self.line:
                prev_x = self.line[-1][0]
                prev_font = self.line[-1][2]
                x = prev_x + prev_font.measure(" ") + prev_font.measure(self.line[-1][1])
            else:
                x = 0
            self.line.append((x, word, font,self.superscript))
        else:
            # Add to BUFFER (not display_list) — no y yet!
            self.line.append((self.cursor_x, word, font, self.superscript))
    
    # Move cursor
        if self.use_rtl:
            self.cursor_x -= w + space_w
        else:
            self.cursor_x += w + space_w

    def pre_text(self, text):
        buffer = ""
        for c in text:
            if c == "\n":
                if buffer:
                    self.pre_word(buffer)
                    buffer = ""
                self.flush()               
            elif c == " ":
                if buffer:
                    self.pre_word(buffer)
                    buffer = ""
                self.cursor_x += self.get_pre_font().measure(" ")
            elif c == "\t":
                if buffer:
                    self.pre_word(buffer)
                    buffer = ""
                font = self.get_pre_font()
                char_w = font.measure("M")  
                if char_w <= 0:
                    char_w = font.measure(" ")
                stop_w = char_w * 8
                offset = self.cursor_x - HSTEP
            
                remainder = offset % stop_w
                advance = stop_w - remainder if remainder != 0 else stop_w
                self.cursor_x += advance
            else:
                buffer += c
        if buffer:
            self.pre_word(buffer)

    def pre_word_small_caps(self, word):
        for char in word:
            if char.islower():
                font = get_mono_font(self.size - 4, "bold", self.style)
                display_char = char.upper()
            else:
                font = self.get_pre_font()
                display_char = char
            
            w = font.measure(display_char)
            self.line.append((self.cursor_x, display_char, font, self.superscript))
            if self.use_rtl:
                self.cursor_x -= w
            else:
                self.cursor_x += w


    def get_pre_font(self):
        return get_mono_font(self.size, self.weight, self.style)

    def pre_word(self, word):
        if self.small_caps:
            self.pre_word_small_caps(word)
            return
        
        font = self.get_pre_font()
        w = font.measure(word)
        if self.is_title:
            if self.line:
                prev_x = self.line[-1][0]
                prev_font = self.line[-1][2]
                x = prev_x + prev_font.measure(word) 
            else:
                x = self.cursor_x
            self.line.append((x, word, font, self.superscript))
        else:
            self.line.append((self.cursor_x, word, font, self.superscript))
        self.cursor_x += w

    def flush(self):
        if not self.line:
            self.cursor_x = WIDTH - HSTEP if self.use_rtl else HSTEP
            return
        
        # Get metrics for all words in the current line
        metrics = [font.metrics() for x, word, font, is_superscript in self.line]
        max_ascent = max([m["ascent"] for m in metrics])
        max_descent = max([m["descent"] for m in metrics])
        
        # Calculate the baseline
        baseline = self.cursor_y + 1.25 * max_ascent
        
        x_offset = 0
        if self.is_title and self.line:
            # Calculate total width of the line
            last_x = self.line[-1][0]
            last_font = self.line[-1][2]
            last_word = self.line[-1][1]
            total_width = last_x + last_font.measure(last_word) + last_font.measure(" ")
            
            # Calculate left padding to center
            left_pad = (WIDTH - HSTEP - total_width) / 2
            if left_pad < 0:
                left_pad = 0
            
            # Shift all words
            x_offset = left_pad
        # Move words from buffer to display list with correct Y
        for x, word, font, is_superscript in self.line:  # ← Unpack is_superscript
            if is_superscript:
                normal_ascent = self._get_normal_ascent()
                y = baseline - normal_ascent
            else:
                y = baseline - font.metrics("ascent")
            
            self.display_list.append((x + x_offset, y, "text", word, font))
        
        # Update cursor_y to move past this line
        if self.superscript:
            pass
        else:
            self.cursor_y = baseline + 1.25 * max_descent
        
        # Reset the line buffer and x cursor
        self.line = []
        self.cursor_x = WIDTH - HSTEP if self.use_rtl else HSTEP
    
    def _get_normal_ascent(self):
        # Create a temporary font of size 12 to measure the "normal" height
        normal_font = tkinter.font.Font(size=12)
        return normal_font.metrics("ascent")

    def hyphenate_word(self, word, font, space_w):
        # Find ALL soft hyphen positions
        sh_positions = []
        start = 0
        while True:
            pos = word.find(SOFT_HYPHEN, start)
            if pos == -1:
                break
            sh_positions.append(pos)
            start = pos + 1
        
        if not sh_positions:
            # No soft hyphens, force wrap
            self.flush()
            self.word(word)
            return

        # Try to find the best break point (last one that fits)
        for sh_pos in reversed(sh_positions):
            part1 = word[:sh_pos]
            w1 = font.measure(part1)
            
            # Check if part1 + hyphen + space fits
            if self.use_rtl:
                if self.cursor_x - w1 - font.measure("-") - space_w >= 0:
                    self._break_and_flush(word, sh_pos, font, space_w)
                    return
            else:
                if self.cursor_x + w1 + font.measure("-") + space_w <= WIDTH - HSTEP:
                    self._break_and_flush(word, sh_pos, font, space_w)
                    return
        
        # No break point fits, force wrap
        self.flush()
        self.word(word)

    def _break_and_flush(self, word, sh_pos, font, space_w):
        # Split the word
        part1 = word[:sh_pos]
        part2 = word[sh_pos + 1:]
        
        # Draw part1 with a hyphen
        display_part1 = part1 + "-"
        
        # Add to buffer
        if self.is_title:
            if self.line:
                prev_x = self.line[-1][0]
                prev_font = self.line[-1][2]
                x = prev_x + prev_font.measure(" ") + prev_font.measure(self.line[-1][1])
            else:
                x = 0
            self.line.append((x, display_part1, font, self.superscript))
        else:
            self.line.append((self.cursor_x, display_part1, font, self.superscript))
        
        # Move cursor for part1 + hyphen
        w1 = font.measure(part1)
        if self.use_rtl:
            self.cursor_x -= w1 + font.measure("-") + space_w
        else:
            self.cursor_x += w1 + font.measure("-") + space_w
            
        # Flush to move to next line
        self.flush()
        
        # Recursively handle the remainder
        self.word(part2)

    def _break_and_flush_small_caps(self, word, sh_pos):
        # Split the word
        part1 = word[:sh_pos]
        part2 = word[sh_pos + 1:]
        
        # Draw part1 with a hyphen
        display_part1 = part1 + "-"
        
        # Use the small caps font for part1
        font_small_caps = get_font(self.size - 4, "bold", "roman")
        space_font = get_font(self.size, self.weight, self.style)
        
        # Measure part1 for cursor movement
        w1 = font_small_caps.measure(display_part1)
        space_w = font.measure(" ")
        
        # Add to buffer
        if self.is_title:
            if self.line:
                prev_x = self.line[-1][0]
                prev_font = self.line[-1][2]
                x = prev_x + prev_font.measure(" ") + prev_font.measure(self.line[-1][1])
            else:
                x = 0
            self.line.append((x, display_part1, font_small_caps, self.superscript))
        else:
            self.line.append((self.cursor_x, display_part1, font_small_caps, self.superscript))
        
        # Move cursor for part1 + hyphen
        if self.use_rtl:
            self.cursor_x -= w1 + font_small_caps.measure("-") + space_w
        else:
            self.cursor_x += w1 + font_small_caps.measure("-") + space_w
            
        # Flush to move to next line
        self.flush()
        
        # Recursively handle the remainder
        self.word(part2)
    
    
    def measure_small_caps_word(self, word):
        w = 0
        for char in word:
            if char.islower():
                font = get_font(self.size - 4, "bold", "roman")
            else:
                font = get_font(self.size, self.weight, self.style)
            w += font.measure(char)
        return w

    
    def word_small_caps(self, word):
        # Handle soft hyphens: remove them for measurement but keep the structure
        clean_word = word.replace(SOFT_HYPHEN, "")
        
        # Measure the whole word first
        w = 0
        for char in word:
            if char.islower():
                font = get_font(self.size - 4, "bold", "roman")
            else:
                font = get_font(self.size, self.weight, self.style)
            w += font.measure(char)
        space_w = font.measure(" ")
        
        # Check if word fits on the current line
        if self.use_rtl:
            if self.cursor_x - w - space_w < 0:
                if SOFT_HYPHEN in word:
                    self.hyphenate_word_small_caps(word)
                    return
                else:
                    self.flush()
        else:
            if self.cursor_x + w + space_w > WIDTH - HSTEP:
                if SOFT_HYPHEN in word:
                    self.hyphenate_word_small_caps(word)
                    return
                else:
                    self.flush()

        # Process each character
        for char in word:
            # Determine the font for this character
            if char.islower():
                # Small caps: bold, smaller, uppercase
                small_caps_size = self.size - 4
                font = get_font(small_caps_size, "bold", "roman")
                display_char = char.upper()
            else:
                # Normal font
                font = get_font(self.size, self.weight, self.style)
                display_char = char
            
            w = font.measure(display_char)
            space_w = font.measure(" ")
        
            # Check if character fits on the current line
            if self.use_rtl:
                if self.cursor_x - w - space_w < 0:
                    self.flush()
            else:
                if self.cursor_x + w + space_w > WIDTH - HSTEP:
                    self.flush()

            if self.is_title:
                if self.line:
                    prev_x = self.line[-1][0]
                    prev_font = self.line[-1][2]
                    x = prev_x + prev_font.measure(" ") + prev_font.measure(self.line[-1][1])
                else:
                    x = 0
                self.line.append((x, display_char, font, self.superscript))
            else:
                self.line.append((self.cursor_x, display_char, font, self.superscript))
        
        # Move cursor
            if self.use_rtl:
                self.cursor_x -= w
            else:
                self.cursor_x += w

    def hyphenate_word_small_caps(self, word):
        # Find ALL soft hyphen positions
        sh_positions = []
        start = 0
        while True:
            pos = word.find(SOFT_HYPHEN, start)
            if pos == -1:
                break
            sh_positions.append(pos)
            start = pos + 1
        
        if not sh_positions:
            # No soft hyphens, force wrap
            self.flush()
            self.word(word)
            return

        # Try to find the best break point (last one that fits)
        for sh_pos in reversed(sh_positions):
            part1 = word[:sh_pos]
            w1 = 0
            for char in part1:
                if char.islower():
                    font = get_font(self.size - 4, "bold", "roman")
                else:
                    font = get_font(self.size, self.weight, self.style)
                w1 += font.measure(char)
            space_w = font.measure(" ")
            
            # Check if part1 + hyphen + space fits
            if self.use_rtl:
                if self.cursor_x - w1 - get_font(self.size, "bold", "roman").measure("-") - space_w >= 0:
                    self._break_and_flush_small_caps(word, sh_pos)
                    return
            else:
                if self.cursor_x + w1 + get_font(self.size, "bold", "roman").measure("-") + space_w <= WIDTH - HSTEP:
                    self._break_and_flush_small_caps(word, sh_pos)
                    return
        
        # No break point fits, force wrap
        self.flush()
        self.word(word)

    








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





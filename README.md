# My Personal Browser and development log

## Table of Contents:
    1. Why this exists
    2. Features
    3. Work log

### 1. Why this exists.
    I just decided to build my own browser as my next project so I have something that's better than what I am using now (Chrome, Brave etc.)

### 2. Features (intended).
    1. Built-in ad blockers
    2. TTS, highlighting for webpages and files,  and other accessibility features that help with studying. 
    3. More will be added later as I see fit. 

### 3. Work log

    - Note: This is not an update log. This is a log of my experience learning to build the initial version from https://browser.engineering/http.html. 
    
    14/11/26:
        - I started the project by building the url.py file. The base line code inside the file can:
            1. Parse a URL into a scheme, host, port, and path;
            2. Connect to that host using the socket and ssl libraries;
            3. Send an HTTP request to that host, including a Host header;
            4. Split the HTTP response into a status line, headers, and a body;
            5. Print the text (and not the tags) in the body.

        - To complete  additional exercises 1-1 and 1-2, I added some additional items to the code:
            1. Declared we're using 'HTTP 1.1' by changijng to it from 'HTTP 1.0' in line 
            2.  Added the 'Connection' header  to request() with the value of 'close'
            3.  Added the 'User-Agent' header to request()(with a value of my choice) and made it easier to add new headers in the future by using a header dictionary rather than separate 'request +=' statements
            4.  Modified the  parser ( The '__init__' block)  to accept urls with the 'file' scheme and let them bypass the host-port logic
            5.  Modiefied request() to use open() rather than socket for files(These are local files)

import socket
import sys
import threading

HOST = "127.0.0.1"
PORT = 3500

STATUS_MESSAGES = {
    "100": "JOINED.",
    "101": "Error: That username is already in use.",
    "102": "Error: Username is longer than 16 characters.",
    "103": "Error: Username must contain only a-z, A-Z, or 0-9.",
    "104": "Error: Username is missing or empty.",
    "200": "Exited chatroom. Closing connection...",
    "300": "Public message sent.",
    "301": "Error: Public message exceeds 1000 characters.",
    "400": "Private message sent.",
    "401": "Error: No user with that username is in the room.",
    "402": "Error: Private message exceeds 1000 characters.",
    "403": "Error: Recipient username is missing, >16 chars, or has illegal characters.",
    "500": "Error: Malformed line, invalid UTF-8, invalid state, or illegal newline.",
}


def receive_messages(sock: socket.socket, stop_event: threading.Event) -> None:
    """Background thread to read lines terminated by \\r\\n from the server."""
    buffer = b""
    try:
        while not stop_event.is_set():
            chunk = sock.recv(1024)
            if not chunk:
                print("\n[Server closed the connection]")
                stop_event.set()
                break

            buffer += chunk
            while b"\r\n" in buffer:
                line_bytes, buffer = buffer.split(b"\r\n", 1)
                line = line_bytes.decode("utf-8", errors="replace")

                if line in STATUS_MESSAGES:
                    print(f"\r[{line}] {STATUS_MESSAGES[line]}\n> ", end="", flush=True)
                    if line == "200":
                        stop_event.set()
                        return
                else:
                    # Incoming chat broadcast or private message
                    print(f"\r{line}\n> ", end="", flush=True)
    except OSError:
        if not stop_event.is_set():
            print("\n[Connection lost]")
            stop_event.set()


def print_help() -> None:
    print(
        "\nAvailable Commands:\n"
        "  JOIN <username>              - Join the chat (1-16 alphanumeric chars)\n"
        "  PUBLIC <message>             - Send a message to everyone\n"
        "  PRIVATE <user> <message>     - Send a direct message to <user>\n"
        "  EXIT                         - Leave the chatroom\n"
        "  HELP                         - Show this command list\n"
    )


def main() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((HOST, PORT))
    except ConnectionRefusedError:
        print(f"Could not connect to server at {HOST}:{PORT}. Is it running?")
        sys.exit(1)

    print(f"Connected to chatroom server at {HOST}:{PORT}")
    print_help()

    stop_event = threading.Event()
    reader_thread = threading.Thread(
        target=receive_messages, args=(sock, stop_event), daemon=True
    )
    reader_thread.start()

    try:
        while not stop_event.is_set():
            user_input = input("> ")
            if stop_event.is_set():
                break

            if user_input.strip().upper() == "HELP":
                print_help()
                continue

            # Send raw input + strict \r\n required by the server protocol
            payload = (user_input + "\r\n").encode("utf-8")
            sock.sendall(payload)

            if user_input == "EXIT":
                # Wait briefly for the server's 200 response before exiting
                reader_thread.join(timeout=1.0)
                break
    except (KeyboardInterrupt, EOFError):
        print("\nDisconnecting...")
        try:
            sock.sendall(b"EXIT\r\n")
        except OSError:
            pass
    finally:
        stop_event.set()
        sock.close()


if __name__ == "__main__":
    main()

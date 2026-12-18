from enum import Enum
import socket
import threading

import UUIDGenerator

from Crasher import Crasher
from PacketUtils import PacketUtils
from client_packets.ClientHandshakePacket import ClientHandshakePacket
from client_packets.ClientLoginStartPacket import ClientLoginStartPacket
from independent_modules.ThreadManager import ThreadManager
from player import Player
from player.JoinModuleServerDataSender import JoinModuleServerDataSender
from server_packets.ChatMessagePacket import ChatMessagePacket
from server_packets.PositionAndLookPacket import PositionAndLookPacket


class JoinState(Enum):
    DISCONNECTED = 0
    LOGIN = 1
    PLAY = 2


class JoinModule:
    def __init__(self, player: Player.Player):
        self.compression = False
        self.compression_threshold = -1
        self.ip = None
        self.port = None
        self.external_nick = None
        self.socket = None
        self.player = player
        self.join_module_sender = JoinModuleServerDataSender()
        self.join_module_sender_thread = threading.Thread(target=self.join_module_sender.send_packet_loop)
        self.join_module_sender_thread.daemon = True
        self.crasher = Crasher()
        self.join_states = JoinState
        self.join_state = JoinState.DISCONNECTED
        self._quit_lock = threading.Lock()

        self.compression_buffer = bytearray()

    def connect(self):
        from independent_modules import Console

        self.compression = False
        self.player.external_compression = -1
        self.player.join_module_data_downloader.buffer.clear()

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as self.socket:
            self.socket.connect((self.ip, self.port))
            Console.sendConsoleMessage(f"Tworzenie polaczenia z {self.ip}:{self.port} ")
            if not self.player.bungee:
                self.socket.sendall(ClientHandshakePacket(server_addr=self.ip, server_port=self.port).encode())
            else:
                self.socket.sendall(
                    ClientHandshakePacket(
                        server_addr=f"127.0.0.1\x00127.0.0.1\x00{UUIDGenerator.generate_uuid(ign=self.external_nick)}\x00[]",
                        server_port=self.port,
                    ).encode()
                )
            Console.sendConsoleMessage("Wysylanie handshake...")
            self.socket.sendall(ClientLoginStartPacket(self.external_nick).encode())
            Console.sendConsoleMessage("Wysylanie login start...")

            self.join_state = JoinState.LOGIN
            self.player.join_module_data_downloader.downloadData(socket=self.socket, player=self.player)

    def handle_login_packet(self, packet_data):
        from independent_modules import Console

        packet_length, bytes_read = PacketUtils.read_varint_from_bytes(packet_data)
        offset = bytes_read
        packet_id, bytes_read2 = PacketUtils.read_varint_from_bytes(packet_data, offset)
        offset += bytes_read2
        Console.sendConsoleMessage(f"Otrzymano pakiet o dlugosci {packet_length} i id {packet_id}")

        if packet_id == 3:
            self.player.external_compression, _ = PacketUtils.read_varint_from_bytes(packet_data, offset)
            self.compression = self.player.external_compression >= 0
            Console.sendConsoleMessage("JOIN: Kompresja wlaczona")
            Console.sendConsoleMessage(f"Setting compression !!!! {self.player.external_compression}")
        elif packet_id == 2:
            uuid_len, bytes_read = PacketUtils.read_varint_from_bytes(packet_data, offset)
            offset += bytes_read
            uuid = packet_data[offset:offset + uuid_len].decode("utf-8")
            offset += uuid_len

            nick_len, bytes_read = PacketUtils.read_varint_from_bytes(packet_data, offset)
            offset += bytes_read
            nick = packet_data[offset:offset + nick_len].decode("utf-8")
            Console.sendConsoleMessage(f"Odebrano login success! UUID: {uuid} IGN: {nick}")

            self.join_state = JoinState.PLAY
            self.player.player_state = self.player.player_states.CONNECTED_TO_EXTERNAL_SERVER
            Console.sendConsoleMessage("Starting the join module sender")
            self.join_module_sender_thread = threading.Thread(
                target=self.join_module_sender.send_packet_loop,
                args=(self.player, self.socket),
            )
            self.join_module_sender_thread.daemon = True
            self.join_module_sender_thread.start()
        elif packet_id == 0:
            reason_len, bytes_read = PacketUtils.read_varint_from_bytes(packet_data, offset)
            offset += bytes_read
            reason = packet_data[offset:offset + reason_len].decode("utf-8")
            self.player.sendPacket(ChatMessagePacket(sender=None, message=f"Disconnected during login: {reason}"))
            self.quit()

    def quit(self):
        with self._quit_lock:
            if self.join_state == JoinState.DISCONNECTED:
                return
            self.join_state = JoinState.DISCONNECTED
        self.compression = False
        self.player.external_compression = -1
        self.player.sendPacket(PositionAndLookPacket(x=30000, y=50, z=6000, yaw=0, pitch=15, flags=0))
        if self.socket is not None:
            try:
                self.socket.close()
            except OSError:
                pass
        self.player.player_state = self.player.player_states.CONNECTED_TO_PROXY_LOBBY
        ThreadManager.stop_thread(self.join_module_sender_thread)








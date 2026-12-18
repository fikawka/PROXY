import threading
import time
from enum import Enum
from queue import Queue
from random import Random

from player.GameLogic import GameLogic
from player.JoinModule import JoinModule
from player.JoinModuleServerDataDownloader import JoinModuleServerDataDownloader
from player.PlayerDataReceiverLoop import PlayerDataReceiverLoop
from player.PlayerDataSenderLoop import PlayerDataSenderLoop
from player.PlayerPacketHandler import PlayerPacketHandler
from Packet import Packet
from independent_modules import PlayerList
from independent_modules.ThreadManager import ThreadManager


class Player:
    def __init__(self, client_socket, adress, name):
        self.client_socket = client_socket
        self.player_data_receiver_loop = PlayerDataReceiverLoop(self)
        self.player_packet_handler = PlayerPacketHandler(player=self)
        self.player_data_sender_loop = PlayerDataSenderLoop(self)
        self.gamelogic = GameLogic(player=self)
        self.external_socket = None
        self.adress = adress
        self.isconnected = True
        self.added_to_playerlist = False
        self._disconnect_lock = threading.Lock()
        self.receiver_thread = threading.Thread(target=self.player_data_receiver_loop.receiver_loop)
        self.receiver_thread.daemon = True
        self.sender_thread = threading.Thread(target=self.player_data_sender_loop.tick_loop)
        self.sender_thread.daemon = True
        self.packet_queue = Queue()
        self.buffer = bytearray()
        self.external_buffer = bytearray()
        self.tick_counter = 0
        self.name = None
        self.connected_to_external = False
        self.external_name = None
        self.playerlist = PlayerList.PlayerList()
        self.packet_from_external_queue = Queue()
        self.raw_packet_queue = Queue()
        self.do_wyslania_queue = Queue()
        self.external_compression = -1
        self.joiner = JoinModule(self)
        self.player_states = PlayerState
        self.player_state = PlayerState.HANDSHAKE
        self.join_module_data_downloader = JoinModuleServerDataDownloader()
        self.bungee = False

        self.start_connection()



        # Watek do odbierania pakietow przez serwer otrzymanych od gracza (Ciągle bez ticków)
        # Wątek służacy do wysyłania pakietów przez serwer do gracza (20tps - co 0.05s)

    def create_join_thread(self):
        join_thread = threading.Thread(target=self.joiner.connect)
        join_thread.daemon = True
        return join_thread

    def extend_external_buffer(self, data):
        self.external_buffer.extend(data)
    def join_server(self, ip, port, ign_on_server):
        self.joiner.ip = ip
        self.joiner.port = port
        self.joiner.external_nick = ign_on_server
        watek = self.create_join_thread()
        watek.start()


    def start_connection(self):
        """Start receiver and sender loops immediately; handshake and login run inside the loop."""
        ThreadManager.addThread(self.receiver_thread)
        ThreadManager.addThread(self.sender_thread)

    def disconnect(self):
        with self._disconnect_lock:
            if not self.isconnected:
                return
            self.isconnected = False
            self.player_state = PlayerState.DISCONNECTED
        try:
            self.client_socket.close()
        except OSError:
            pass
        if self.added_to_playerlist and self.name is not None:
            self.playerlist.removePlayer(self.name)
            self.added_to_playerlist = False
        ThreadManager.disconnectPlayerThread(self.sender_thread)
        ThreadManager.disconnectPlayerThread(self.receiver_thread)

    def disconnect_login(self):
        with self._disconnect_lock:
            if not self.isconnected:
                return
            self.isconnected = False
            self.player_state = PlayerState.DISCONNECTED
        try:
            self.client_socket.close()
        except OSError:
            pass
        ThreadManager.disconnectPlayerThread(self.sender_thread)
        ThreadManager.disconnectPlayerThread(self.receiver_thread)

    def easySendBytes(self, data: bytes):
        if not self.isconnected:
            return
        try:
            self.client_socket.sendall(data)
        except (ConnectionAbortedError, ConnectionResetError, OSError) as e:
            print(e)
            self.disconnect()

    def easySendPacket(self, packet: Packet): # Wysyła pakiet odrazu, omija kolejke oraz TPS
        self.easySendBytes(packet.encode())
    def setisConnected(self, is_connected: bool):
        self.isconnected = is_connected
    def sendPacket(self, packet: Packet):
        self.do_wyslania_queue.put(packet.encode())

    def getName(player: Player):
        return player.name

    def read_varint_from_bytes(self, data_bytes, offset=0):
        num_read = 0
        result = 0

        while True:
            if offset + num_read >= len(data_bytes):
                raise ValueError("Za mało danych na VarInt")

            read_byte = data_bytes[offset + num_read]
            value = read_byte & 0x7F
            result |= value << (7 * num_read)
            num_read += 1

            if (read_byte & 0x80) == 0:
                break

            if num_read > 5:
                raise ValueError("VarInt jest za długi!")

        return result, num_read
class PlayerState(Enum):
    DISCONNECTED = 0
    HANDSHAKE = 1
    STATUS = 2
    LOGIN = 3
    CONNECTED_TO_PROXY_LOBBY = 4
    CONNECTED_TO_EXTERNAL_SERVER = 5




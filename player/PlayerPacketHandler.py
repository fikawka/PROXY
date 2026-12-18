import CommandHandler
from PacketUtils import PacketUtils
from independent_modules import Console, PlayerList, ProxyChat
from server_packets.ChatMessagePacket import ChatMessagePacket
from server_packets.JoinGamePacket import JoinGamePacket
from server_packets.LoginDisconnectPacket import LoginDisconnectPacket
from server_packets.LoginSuccessPacket import LoginSuccessPacket
from server_packets.PingPacket import PingPacket
from server_packets.PlayerAbilitiesPacket import PlayerAbilitiesPacket
from server_packets.PlayerListHeaderAndFooterPacket import PlayerListHeaderAndFooterPacket
from server_packets.PositionAndLookPacket import PositionAndLookPacket
from server_packets.SpawnPositionPacket import SpawnPositionPacket


class PlayerPacketHandler:
    def __init__(self, player):
        self.player = player

    def handle_packet(self, packet_data):
        if len(packet_data) < 1:
            return
        try:
            packet_length, bytes_read = PacketUtils.read_varint_from_bytes(packet_data)
            offset = bytes_read
            packet_id, bytes_read2 = PacketUtils.read_varint_from_bytes(packet_data, offset)
            offset += bytes_read2

            state = self.player.player_state
            states = self.player.player_states

            if state == states.HANDSHAKE:
                self._handle_handshake(packet_id, packet_data, offset)
            elif state == states.STATUS:
                self._handle_status(packet_id, packet_data)
            elif state == states.LOGIN:
                self._handle_login(packet_length, packet_id, packet_data, offset)
            elif state == states.CONNECTED_TO_PROXY_LOBBY:
                self._handle_play(packet_id, packet_data, offset)

        except (ConnectionAbortedError, UnicodeDecodeError, ValueError) as e:
            print(e)
            self.player.disconnect()

    def _handle_handshake(self, packet_id: int, packet_data: bytes, offset: int):
        if packet_id != 0:
            self.player.disconnect_login()
            return

        _protocol_version, bytes_read = PacketUtils.read_varint_from_bytes(packet_data, offset)
        offset += bytes_read
        addr_len, bytes_read = PacketUtils.read_varint_from_bytes(packet_data, offset)
        offset += bytes_read
        if offset + addr_len + 2 > len(packet_data):
            raise ValueError("Za mało danych w pakiecie Handshake")
        _server_address = packet_data[offset:offset + addr_len].decode("utf-8")
        offset += addr_len
        _server_port = int.from_bytes(packet_data[offset:offset + 2], "big")
        offset += 2
        next_state, _ = PacketUtils.read_varint_from_bytes(packet_data, offset)

        if next_state == 1:
            self.player.player_state = self.player.player_states.STATUS
        elif next_state == 2:
            self.player.player_state = self.player.player_states.LOGIN
        else:
            self.player.disconnect_login()

    def _handle_status(self, packet_id: int, packet_data: bytes):
        if packet_id == 0:
            self.player.easySendPacket(PingPacket("config/motd.json"))
        elif packet_id == 1:
            self.player.easySendBytes(packet_data)
            self.player.disconnect_login()
        else:
            self.player.disconnect_login()

    def _handle_login(self, packet_length: int, packet_id: int, packet_data: bytes, offset: int):
        if packet_id != 0:
            self.player.disconnect_login()
            return

        user_length, bytes_read = PacketUtils.read_varint_from_bytes(packet_data, offset)
        offset += bytes_read
        if offset + user_length > len(packet_data):
            raise ValueError("Za mało danych na nazwę gracza")
        self.player.name = packet_data[offset:offset + user_length].decode("utf-8")

        print(f"Packet Received: ID: {packet_id}, length: {packet_length}, username: {self.player.name} ")
        if self.player.name in PlayerList.nameList:
            Console.sendConsoleMessage(f"Player {self.player.name} tried to connect however he is already connected")
            self.player.easySendPacket(LoginDisconnectPacket("You are already connected to this server!"))
            self.player.disconnect_login()
            return

        self.player.easySendPacket(LoginSuccessPacket(self.player.name))
        self.player.easySendPacket(
            JoinGamePacket(entity_id=1, gamemode=0, dimension=0, difficulty=0, max_players=100, level_type="flat")
        )
        self.player.easySendPacket(SpawnPositionPacket(0, 64, 0))
        self.player.easySendPacket(PlayerAbilitiesPacket(flags=0, flying_speed=0.05, fov_modifier=0.1))
        self.player.easySendPacket(PositionAndLookPacket(x=0, y=64, z=0, yaw=0, pitch=0, flags=0))

        if not self.player.isconnected:
            return

        self.player.playerlist.addPlayer(self.player)
        self.player.added_to_playerlist = True
        self.player.tick_counter = 0
        self.player.player_state = self.player.player_states.CONNECTED_TO_PROXY_LOBBY

        self.player.easySendPacket(ChatMessagePacket(sender="", message="Witamy na proxy!", bold="true"))
        self.player.easySendPacket(
            ChatMessagePacket(sender="", message="Aby zobaczyc dostepne komendy wpisz ,help", bold="true")
        )
        self.player.sendPacket(PlayerListHeaderAndFooterPacket(header="Witamy na proxy", footer="", color="green"))

    def _handle_play(self, packet_id: int, packet_data: bytes, offset: int):
        if packet_id == 0x01:
            string_length, bytes_read = PacketUtils.read_varint_from_bytes(packet_data, offset)
            offset += bytes_read
            mess = packet_data[offset:offset + string_length].decode("utf-8")
            print(mess)
            if mess.startswith(","):
                CommandHandler.handleCommand(gracz=self.player, command=mess)
            if mess.startswith("!"):
                ProxyChat.addChatMessage(player=self.player, message=mess)

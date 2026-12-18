# Zajmuje sie pobieraniem od serwera danych
from PacketUtils import PacketUtils
from independent_modules import Console
from player import PacketChecker, PacketTranslator


class JoinModuleServerDataDownloader:
    def __init__(self):
        self.buffer = bytearray()

    def downloadData(self, socket, player):
        joiner = player.joiner
        while joiner.join_state != joiner.join_states.DISCONNECTED and player.isconnected:
            try:
                data = socket.recv(4096)
                if not data:
                    joiner.quit()
                    break
                self.buffer.extend(data)
                while joiner.join_state != joiner.join_states.DISCONNECTED and player.isconnected:
                    if len(self.buffer) < 1:
                        break
                    try:
                        packet_length, bytes_read = PacketUtils.read_varint_from_buffer(self.buffer)
                    except ValueError as e:
                        if "za długi" in str(e):
                            Console.sendConsoleMessage(f"Error: {e}")
                            joiner.quit()
                            return
                        break
                    if packet_length < 0:
                        joiner.quit()
                        return
                    total_packet_size = bytes_read + packet_length
                    if len(self.buffer) < total_packet_size:
                        break
                    packet_data = bytes(self.buffer[:total_packet_size])
                    del self.buffer[:total_packet_size]

                    if player.external_compression < 0:
                        uncompressed_packet = packet_data
                    else:
                        uncompressed_packet = PacketTranslator.translate_packet_from_compressed_to_decompressed(
                            packet_data=packet_data
                        )

                    if joiner.join_state == joiner.join_states.LOGIN:
                        joiner.handle_login_packet(uncompressed_packet)
                    elif joiner.join_state == joiner.join_states.PLAY:
                        PacketChecker.check_and_pass_incoming(player=player, packet_data=uncompressed_packet)
            except Exception as e:
                Console.sendConsoleMessage(f"Error: {e}")
                joiner.quit()

                break




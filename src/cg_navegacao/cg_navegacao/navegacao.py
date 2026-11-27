import rclpy
from rclpy.node import Node
from cg_interfaces.srv import MoveCmd, Reset
from cg_interfaces.msg import RobotSensors
from rclpy.qos import qos_profile_sensor_data

class navegador(Node):
    def __init__(self):
        super().__init__('teleop_keyboard')
        self.move_cli = self.create_client(MoveCmd, '/move_command')
        self.reset_cli = self.create_client(Reset, '/reset')
        
        while not self.move_cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Move service not available, waiting again...')
        while not self.reset_cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Reset service not available, waiting again...')
            
        self.move_req = MoveCmd.Request()

        self.ultimo_sensor = None

        self.sensor_sub = self.create_subscription(
            RobotSensors,                    # 1. Tipo da mensagem (igual ao .msg)
            '/culling_games/robot_sensors',  # 2. Nome exato do tópico
            self.callback_sensor,            # 3. Função que roda quando chega uma msg
            qos_profile_sensor_data,         # 4. QoS (tem que bater com o Game.py!)
        )

    def send_move_request(self, direction):
        self.move_req.direction = direction
        self.future = self.move_cli.call_async(self.move_req)
        rclpy.spin_until_future_complete(self, self.future)
        return self.future.result()

    def send_reset_request(self, is_random=False):
        reset_req = Reset.Request()
        reset_req.is_random = is_random
        self.future = self.reset_cli.call_async(reset_req)
        rclpy.spin_until_future_complete(self, self.future)
        return self.future.result()

    
    def callback_sensor(self, msg):
        self.ultimo_sensor = msg


    # Daqui pra baixo, self.ultimo_sensor já tem dados reais!
    


def main(args=None):
     
     while self.ultimo_sensor is None:
        rclpy.spin_once(self, timeout_sec=0.1)
     self.get_logger().info(f'Baixo: {self.ultimo_sensor.down}, Direita: {self.ultimo_sensor.right}')
    
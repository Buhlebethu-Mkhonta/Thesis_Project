from mavros_msgs.msg import State, ExtendedState
from geometry_msgs.msg import PoseStamped, TwistStamped
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy



class VehicleState:
    """
    Interface for vehicle state information received from MAVROS.

    The class subscribes to MAVROS topics and stores the latest
    vehicle state, position, and velocity information.
    """

    def __init__(self, node):

        # MAVROS publishes these telemetry topics using BEST_EFFORT.
        # The subscriber must use a compatible reliability policy.
        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )

        # Store the most recently received MAVROS messages.
        self.state = State()
        self.extended_state = ExtendedState()
        self.pose = PoseStamped()
        self.twist = TwistStamped()

        # Vehicle connection, arming and flight mode.
        node.create_subscription(
            State,
            '/mavros/state',
            self.state_callback,
            qos
        )

        # Landed / airborne state.
        node.create_subscription(
            ExtendedState,
            '/mavros/extended_state',
            self.extended_state_callback,
            qos
        )

        # Local vehicle position.
        node.create_subscription(
            PoseStamped,
            '/mavros/local_position/pose',
            self.pose_callback,
            qos
        )

        # Local vehicle velocity.
        node.create_subscription(
            TwistStamped,
            '/mavros/local_position/velocity_local',
            self.velocity_callback,
            qos
        )

    def state_callback(self, msg):
        """Store the latest vehicle state message."""
        self.state = msg

    def extended_state_callback(self, msg):
        """Store the latest extended state message."""
        self.extended_state = msg

    def pose_callback(self, msg):
        """Store the latest local position message."""
        self.pose = msg

    def velocity_callback(self, msg):
        """Store the latest local velocity message."""
        self.twist = msg

    @property
    def altitude(self):
        """Return the current local altitude in metres."""
        return self.pose.pose.position.z

    @property
    def velocity(self):
        """Return the current local velocity vector in m/s."""
        return self.twist.twist.linear

    @property
    def is_armed(self):
        """Return True when the vehicle is armed."""
        return self.state.armed

    @property
    def is_connected(self):
        """Return True when MAVROS is connected to PX4."""
        return self.state.connected

    @property
    def mode(self):
        """Return the current PX4 flight mode."""
        return self.state.mode

    @property
    def landed_state(self):
        """
        Return whether the vehicle is currently landed.

        MAVROS ExtendedState uses:
            1 = landed
            2 = in air
        """
        return self.extended_state.landed_state == 1
"""Subscribe to MAVROS telemetry and expose the latest vehicle state."""

# ============================================================
# Imports
# ============================================================
from mavros_msgs.msg import State, ExtendedState  # Drone state messages from MAVROS.
from geometry_msgs.msg import PoseStamped, TwistStamped  # Position and velocity messages.
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy


# ============================================================
# Cache and expose MAVROS vehicle state
# ============================================================
class VehicleState:
    """
    Interface for vehicle state information received from MAVROS.

    The class subscribes to MAVROS topics and stores the latest
    vehicle state, position, and velocity information.
    """

    # ============================================================
    # Set up MAVROS telemetry subscriptions
    # ============================================================
    def __init__(self, node):
        """Create telemetry subscriptions using the supplied ROS 2 node."""

        # Use the same message settings that MAVROS uses for telemetry.
        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
        )

        # Start with empty messages until MAVROS sends real data.
        self.state = State()
        self.extended_state = ExtendedState()
        self.pose = PoseStamped()
        self.twist = TwistStamped()

        # Listen for the connection, arming, and flight-mode state.
        node.create_subscription(State, "/mavros/state", self.state_callback, qos)

        # Listen for whether the drone is on the ground or in the air.
        node.create_subscription(ExtendedState, "/mavros/extended_state", self.extended_state_callback, qos)

        # Listen for the drone's local position.
        node.create_subscription(PoseStamped, "/mavros/local_position/pose", self.pose_callback, qos)

        # Listen for the drone's local velocity.
        node.create_subscription(TwistStamped, "/mavros/local_position/velocity_local", self.velocity_callback, qos)

    # ============================================================
    # Update cached vehicle messages
    # ============================================================
    def state_callback(self, msg):
        """Keep the newest basic drone-state message."""
        # Callbacks replace stored messages; properties below expose their latest
        # values without making a new request to MAVROS.
        self.state = msg

    def extended_state_callback(self, msg):
        """Keep the newest landed-state message."""
        self.extended_state = msg

    def pose_callback(self, msg):
        """Keep the newest local position message."""
        self.pose = msg

    def velocity_callback(self, msg):
        """Keep the newest local velocity message."""
        self.twist = msg

    # ============================================================
    # Read position and velocity
    # ============================================================
    @property
    def altitude(self):
        """Return the drone's current height in metres."""
        # MAVROS local position uses an upward z axis, so z is the local height.
        return self.pose.pose.position.z

    @property
    def velocity(self):
        """Return the linear velocity vector (x, y, z), in metres per second."""
        return self.twist.twist.linear

    @property
    def vertical_velocity(self):
        """Return the drone's current vertical velocity in metres per second."""
        return self.twist.twist.linear.z

    # ============================================================
    # Read arming, connection, flight mode, and landed state
    # ============================================================
    @property
    def is_armed(self):
        """Return True when the drone is armed."""
        return self.state.armed

    @property
    def is_connected(self):
        """Return True when MAVROS is connected to PX4."""
        return self.state.connected

    @property
    def mode(self):
        """Return the drone's current PX4 flight mode."""
        return self.state.mode

    @property
    def is_landed(self):
        """
        Return whether the vehicle is currently landed.

        MAVROS uses:
            1 = landed
            2 = in air
        """
        return self.extended_state.landed_state == 1

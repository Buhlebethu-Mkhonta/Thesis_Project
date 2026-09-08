#=====================================
#Subscribe to MAVROS telemetry and expose the latest vehicle state
#=====================================
"""Subscribe to MAVROS telemetry and expose the latest vehicle state."""

#=====================================
#Imports
#=====================================
from mavros_msgs.msg import State, ExtendedState  # Drone state messages from MAVROS.
from geometry_msgs.msg import PoseStamped, TwistStamped  # Position and velocity messages.
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy



#=====================================
#Interface for vehicle state information received from MAVROS
#=====================================
class VehicleState:
    """
    Interface for vehicle state information received from MAVROS.

    The class subscribes to MAVROS topics and stores the latest
    vehicle state, position, and velocity information.
    """

    #=====================================
    #Create telemetry subscriptions using the supplied ROS 2 node
    #=====================================
    def __init__(self, node):
        """Create telemetry subscriptions using the supplied ROS 2 node."""

        # Use the same message settings that MAVROS uses for telemetry.
        qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT, durability=DurabilityPolicy.VOLATILE, history=HistoryPolicy.KEEP_LAST, depth=10)

        # Start with empty messages until MAVROS sends real data.
        self.state = State()
        self.extended_state = ExtendedState()
        self.pose = PoseStamped()
        self.twist = TwistStamped()

        # Listen for the connection, arming, and flight-mode state.
        node.create_subscription(State, '/mavros/state', self.state_callback, qos)

        # Listen for whether the drone is on the ground or in the air.
        node.create_subscription(ExtendedState, '/mavros/extended_state', self.extended_state_callback, qos)

        # Listen for the drone's local position.
        node.create_subscription(PoseStamped, '/mavros/local_position/pose', self.pose_callback, qos)

        # Listen for the drone's local velocity.
        node.create_subscription(TwistStamped, '/mavros/local_position/velocity_local', self.velocity_callback, qos)

    #=====================================
    #Keep the newest basic drone-state message
    #=====================================
    def state_callback(self, msg):
        """Keep the newest basic drone-state message."""
        # Callbacks replace stored messages; properties below expose their latest
        # values without making a new request to MAVROS.
        self.state = msg

    #=====================================
    #Keep the newest landed-state message
    #=====================================
    def extended_state_callback(self, msg):
        """Keep the newest landed-state message."""
        self.extended_state = msg

    #=====================================
    #Keep the newest local position message
    #=====================================
    def pose_callback(self, msg):
        """Keep the newest local position message."""
        self.pose = msg

    #=====================================
    #Keep the newest local velocity message
    #=====================================
    def velocity_callback(self, msg):
        """Keep the newest local velocity message."""
        self.twist = msg

    #=====================================
    #Return the drone's current height in metres
    #=====================================
    @property
    def altitude(self):
        """Return the drone's current height in metres."""
        # MAVROS local position uses an upward z axis, so z is the local height.
        return self.pose.pose.position.z

    #=====================================
    #Return the drone's current movement speed in m/s
    #=====================================
    @property
    def velocity(self):
        """Return the drone's current movement speed in m/s."""
        return self.twist.twist.linear

    #=====================================
    #Return the drone's current vertical velocity in metres per second
    #=====================================
    @property
    def vertical_velocity(self):
        """Return the drone's current vertical velocity in metres per second."""
        return self.twist.twist.linear.z

    #=====================================
    #Return True when the drone is armed
    #=====================================
    @property
    def is_armed(self):
        """Return True when the drone is armed."""
        return self.state.armed

    #=====================================
    #Return True when MAVROS is connected to PX4
    #=====================================
    @property
    def is_connected(self):
        """Return True when MAVROS is connected to PX4."""
        return self.state.connected

    #=====================================
    #Return the drone's current PX4 flight mode
    #=====================================
    @property
    def mode(self):
        """Return the drone's current PX4 flight mode."""
        return self.state.mode

    #=====================================
    #Return whether the vehicle is currently landed
    #=====================================
    @property
    def is_landed(self):
        """
        Return whether the vehicle is currently landed.

        MAVROS uses:
            1 = landed
            2 = in air
        """
        return self.extended_state.landed_state == 1

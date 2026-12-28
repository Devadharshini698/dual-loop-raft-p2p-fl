# Revision 11.8A forwarding design

N0 uses ordinary Flower. N1 and N2 send the completed tensors through a framed loopback TCP connection and return a control token through Flower. N2 permits one fallback attempt through a configured independent relay after a transport error. The collector uses the Flower proxy and control token to select pending results before existing deduplication. This requires the Flower control route to remain available.

The relay is a fixed process. Dynamic peer discovery remains untested. The refusal port affects only the application channel. Participants are trusted, the model is visible to the relay and SHA-256 provides consistency checks without authenticating identity. Up to twelve concurrent handlers have bounded frame reads. The runner terminates the relay after the controller returns.

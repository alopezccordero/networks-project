# Project Overview & Motivation
Nowadays, student face several difficulties throughout their academic journeys that could directly be addressed by AI. Some of the examples are but not limited to missing homework deadlines, looking for course office-hours, applying to internships, drafting emails to professors or simply loosing track of what needs to be prioritized.


When a Large Language Model (either local or cloud-based) is coupled with tools, memory, planning loops and access to a self-hosted server and IoT devices through the network, it is no longer just a LLM, but an AI-Agent that could potentially help a student to spend less time on low-priority tasks.


The main motivation of this project is to automate the different low-priority tasks in a student’s daily life, to reduce the likelihood of a student overlooking assignments, and to have remote access to academic files. 

The objectives are:


-   Remote and secure access to a self-hosted server with academic files and an AI assistant.
-   Deliver schedule, coursework, server-information and priority messages to a Roku projector dashboard.
-   Deliver personalized spoken daily briefings through an Amazon Echo Dot. 


# Devices & System Implementation

This project was implemented using physical devices connected through Wireles Local Area Network (LAN) with a self-hosted server (Lenovo ThinkCentre) IoT devices and the use of Networks knowledge for secure communication (TLS and Public Private Key Encryption).

### Hardware Components

| Device | Operating System / Platform | Purpose |
|---|---|---|
| Lenovo ThinkCentre M920q | Arch Linux | Central server hosting the AI agent, dashboard backend, academic information, and Home Assistant. |
| MSI Cyborg 15 | Windows | Remote server administration, software development, and service access. |
| Aurzen Projector | Roku OS | Client responsible for retrieving and displaying information from the server. |
| Amazon Echo Dot | Amazon Alexa | IoT device responsible for delivering spoken briefings and announcements. |
| iPad | iPadOS | Additional device for remote server access. |

### Network Topology & IP Addressing

In addition to using a local wireless network, Tailscale was used for private overlay network and for devices to communicate using virtual IP's separate from a local network.

-   Network address: 192.168.2.0/24
-   Subnet mask: 255.255.255.0
-   Default gateway: 192.168.2.1
-   Broadcast address: 192.168.2.255
-   Usable host addresses: 192.168.2.1 - 192.168.2.254

| Device | Local IPv4 Address | Tailscale IPv4 Address |
|---|---|---|
| Router | 192.168.2.1 | N/A |
| ThinkCentre | 192.168.2.99 | 100.111.167.15 |
| MSI Laptop | 192.168.2.100 | 100.64.211.32 |
| Roku Projector | 192.168.2.101 | N/A |
| iPad | Not recorded | 100.122.166.56 |
| Echo Dot | 192.168.2.104 | N/A |

While remote administration is done through the Tailscale network, the ThinkCentre (self-hosted server) accesses the projector through LAN. The Echo Dot communication is managed by Amazon's cloud insfrastructure. 

### Scripts

| File | Description |
|---|---|
| `server/metrics.py` | Collects necessary information to fulfill dashboard pages and handles HTTP get requests. |



| `server/https_metrics.py` | Implements TLS encryption between the server and Roku projector. |
| `roku/MetricsTask.brs` | Handles asynchronous HTTPS requests, server certificate verification and validation of the JSON responses received from the server. |
| `scripts/generate_certificates.py` | Generates a private Certificate Authority (CA) and server certificates using OpenSSL. |
| `integrations/echo_control.py` | Communicates through HTTPS requests with Home Assistant. Deliveres spoken anouncements to Echo Dot. |
| `config/dashboard.env.example` | Config exammples - IP addresses - authorized clients - ports. |
| `config/roku-dashboard-https.service.example` | Sets the roku-dashboard HTTPS backend as a linux server. Restarts automatically if server fails. |

### Virtual Private Network & Remote Access

Tailscale was used to establish a Virtual Private Network between the self-hosted server (ThinkCentre) and laptop/ipad. Tailscale uses Wireguard to encrypt the communication between all the devices in the Virtual Network.

![Tailscale status](screenshots/tailscale.png)

SSH protocol was configured on both the laptop and the ipad to communicate with the self-hosted server using a cryptographic key-based authentication 

![SSH settings](screenshots/ssh_settings.png)

The implementation allows the user to access remotely the different files needed (syllabus, resume, calendar) and an AI assistant to manage briefings, alarms, priority tasks and services (which can also be managed by the user through SSH).

## Client-Server communication

The communication between the Roku projector and the self-hosted server fits the *Client Server Architecture*. This communication process uses a custom Python backend that retrieves system information and structured data using JSON.

-   Client: Roku app on the projector (192.168.2.101) requests dashboard information.
-   Server: Python HTTPS service (192.168.2.99:8443) processes the request and sends the JSON.
-   The client repeats this process periodically to display updated information.

Information includes processor usage, memory usage, disk usage, service update, services health, academic deadlines, schedules and important messages

### HTTPS Implementation

TLS was implemented and integrated with a private Certificate Authority and a server sertificate to encrypt the information exchanged between the projector and the self-hosted server using OpenSSL. Additioanlly, the source-IP allowlist was specified in the Python backend scripts for authorized access.

### IoT integration

Home Assistant service was used as the intermediary between the self-hosted server and the Amazon Echo Dot.

Home Assistant and Echo Dot allows the AI assistant to send spoken announcements and briefints (briefing video located in demonstrations). 

Tailscale Serve was configured as an HTTPS reverse proxy to secure Home Assistant access. the reverse proxy receives HTTPS requests through TCP port 8444 and forwards the requests to Home Assistant. The requests to Home Assistant are handled by a Python integration.

![Home Assistant](screenshots/home_assistant.png)

### Diagrams

<p align="center">
  <img src="screenshots/lan_diagram.png" width="45%">
  <img src="screenshots/tailscale_diagram.png" width="45%">
</p>



# Demonstration & Verification

### Roku Dashboard Demonstration

<p align="center">
  <img src="demonstrations/IMG_2280.jpeg" width="48%">
  <img src="demonstrations/IMG_2281.jpeg" width="48%">
</p>

<p align="center">
  <img src="demonstrations/IMG_2282.jpeg" width="48%">
  <img src="demonstrations/IMG_2283.jpeg" width="48%">
</p>

<p align="center">
  <img src="demonstrations/IMG_2284.jpeg" width="48%">
  <img src="demonstrations/IMG_2285.jpeg" width="48%">
</p>

<p align="center">
  <img src="demonstrations/IMG_2286.jpeg" width="48%">
  <img src="demonstrations/IMG_2287.jpeg" width="48%">
</p>

<p align="center">
  <img src="demonstrations/IMG_2288.jpeg" width="48%">
</p>

### Amazon Echo Dot Briefing Demonstration

The following video demonstrates a personalized spoken 
briefing delivered through the Amazon Echo Dot.

[Watch the Amazon Echo Dot Briefing (Video)](https://drive.google.com/file/d/1Ql5onGJnPs0tEVWeLv90O8-9L3Gugwev/view?usp=sharing)

## References

[1] Tailscale, “What is Tailscale?” [Online]. Available: https://tailscale.com/kb/1151/what-is-tailscale

[2] Tailscale, “Tailscale Serve.” [Online]. Available: https://tailscale.com/kb/1312/serve

[3] OpenBSD, “ssh(1)—OpenSSH remote login client.” [Online]. Available: https://man.openbsd.org/ssh

[4] Python Software Foundation, “ssl—TLS/SSL wrapper for socket objects.” [Online]. Available: https://docs.python.org/3/library/ssl.html

[5] Roku, “ifHttpAgent,” *Roku Developer Documentation*. [Online]. Available: https://developer.roku.com/dev/docs/ifhttpagent

[6] Home Assistant, “Alexa Devices.” [Online]. Available: https://www.home-assistant.io/integrations/alexa_devices/

[7] Home Assistant, “Authentication API,” *Home Assistant Developer Documentation*. [Online]. Available: https://developers.home-assistant.io/docs/auth_api/

[8] Nous Research, “Hermes Agent Documentation.” [Online]. Available: https://hermes-agent.nousresearch.com/docs/

<video width="700" controls>
  <source src="demonstrations/IMG_2291.mp4" type="video/quicktime">
</video>

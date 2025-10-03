# Browsers do not allow it by default
#
# - start server
# - open http://mitm.it
# - download certificate
# Firefox:
#  - Preferences -> Privacy & Security -> View Certificates -> Authorities -> import -> pick downloaded cert -> check Trust this CA to identify websites -> OK
# Restart firefox
# Chrome:
#  -> double click on downloaded .crt -> install certificate -> pick local machine (Admin required) -> Place all certificates in the following store -> Trusted root certification authorities -> FInish

server:
	poetry run mitmweb --listen-host 0.0.0.0 --listen-port 8080 -s save_pages.py

cli:
	poetry run mitmproxy --listen-host 0.0.0.0 --listen-port 8080 -s save_pages.py

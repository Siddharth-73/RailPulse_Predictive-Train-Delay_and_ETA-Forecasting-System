#!/bin/sh
set -eu

if [ -s /etc/nginx/certs/origin.pem ] && [ -s /etc/nginx/certs/origin.key ]; then
    cp /usr/local/share/nginx/production.conf /etc/nginx/conf.d/default.conf
fi

// D5XSlicer (D5X-TC) - 5-axis module: access to the digital twin service (d5x-twin serve).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Twin.hpp"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <cctype>
#include <cstring>
#include <mutex>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
using socket_t = SOCKET;
static const socket_t kBadSocket = INVALID_SOCKET;
static void close_socket(socket_t s) { closesocket(s); }
#else
#include <netdb.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/types.h>
#include <unistd.h>
using socket_t = int;
static const socket_t kBadSocket = -1;
static void close_socket(socket_t s) { ::close(s); }
#endif

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

namespace {
bool net_init()
{
#ifdef _WIN32
    static std::once_flag once;
    static bool           ok = false;
    std::call_once(once, [] {
        WSADATA w;
        ok = WSAStartup(MAKEWORD(2, 2), &w) == 0;
    });
    return ok;
#else
    return true;
#endif
}

std::string lower(std::string s)
{
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) { return char(std::tolower(c)); });
    return s;
}
} // namespace

LocalHttpTransport::LocalHttpTransport(const std::string &url, int timeout_ms) : m_url(url), m_timeout_ms(timeout_ms)
{
    std::string u = url;
    if (u.rfind("http://", 0) == 0)
        u = u.substr(7);
    else
        return; // only plain http to localhost
    auto slash = u.find('/');
    if (slash != std::string::npos)
        u = u.substr(0, slash);
    std::string host = u;
    if (!u.empty() && u[0] == '[') { // [::1]:port
        auto e = u.find(']');
        if (e == std::string::npos)
            return;
        host = u.substr(1, e - 1);
        if (e + 2 < u.size() && u[e + 1] == ':')
            m_port = std::atoi(u.c_str() + e + 2);
    } else {
        auto colon = u.rfind(':');
        if (colon != std::string::npos) {
            host   = u.substr(0, colon);
            m_port = std::atoi(u.c_str() + colon + 1);
        }
    }
    host   = lower(host);
    m_host = host;
    m_valid = (host == "127.0.0.1" || host == "localhost" || host == "::1") && m_port > 0 && m_port < 65536;
}

bool LocalHttpTransport::request(const std::string &method, const std::string &path, const std::string &body, int &status,
                                 std::string &response, std::string &error)
{
    status = 0;
    response.clear();
    if (!m_valid) {
        error = "twin URL must be http://127.0.0.1:<port> (localhost only): " + m_url;
        return false;
    }
    if (!net_init()) {
        error = "network init failed";
        return false;
    }
    addrinfo hints{}, *res = nullptr;
    hints.ai_family   = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    std::string port  = std::to_string(m_port);
    if (getaddrinfo(m_host.c_str(), port.c_str(), &hints, &res) != 0 || !res) {
        error = "cannot resolve " + m_host;
        return false;
    }
    socket_t s = kBadSocket;
    for (addrinfo *p = res; p; p = p->ai_next) {
        s = socket(p->ai_family, p->ai_socktype, p->ai_protocol);
        if (s == kBadSocket)
            continue;
#ifdef _WIN32
        DWORD tv = DWORD(m_timeout_ms);
        setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char *>(&tv), sizeof(tv));
        setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, reinterpret_cast<const char *>(&tv), sizeof(tv));
#else
        timeval tv{m_timeout_ms / 1000, (m_timeout_ms % 1000) * 1000};
        setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
        setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
#endif
        if (connect(s, p->ai_addr, int(p->ai_addrlen)) == 0)
            break;
        close_socket(s);
        s = kBadSocket;
    }
    freeaddrinfo(res);
    if (s == kBadSocket) {
        error = "twin not reachable at " + m_url;
        return false;
    }
    std::string req = method + " " + path + " HTTP/1.1\r\nHost: " + m_host + ":" + port +
                      "\r\nUser-Agent: D5XSlicer\r\nAccept: application/json\r\nConnection: close\r\n";
    if (method == "POST")
        req += "Content-Type: application/json\r\nContent-Length: " + std::to_string(body.size()) + "\r\n";
    req += "\r\n";
    if (method == "POST")
        req += body;
    size_t sent = 0;
    while (sent < req.size()) {
        int n = send(s, req.data() + sent, int(std::min<size_t>(req.size() - sent, 1 << 20)), 0);
        if (n <= 0) {
            close_socket(s);
            error = "send failed";
            return false;
        }
        sent += size_t(n);
    }
    std::string raw;
    char        buf[65536];
    for (;;) {
        int n = recv(s, buf, sizeof(buf), 0);
        if (n < 0) {
            close_socket(s);
            error = "receive failed or timeout";
            return false;
        }
        if (n == 0)
            break;
        raw.append(buf, size_t(n));
    }
    close_socket(s);
    auto he = raw.find("\r\n\r\n");
    if (raw.rfind("HTTP/", 0) != 0 || he == std::string::npos) {
        error = "invalid HTTP response";
        return false;
    }
    auto sp = raw.find(' ');
    status  = std::atoi(raw.c_str() + sp + 1);
    std::string headers = lower(raw.substr(0, he));
    std::string payload = raw.substr(he + 4);
    if (headers.find("transfer-encoding: chunked") != std::string::npos) {
        std::string out;
        size_t      pos = 0;
        while (pos < payload.size()) {
            auto eol = payload.find("\r\n", pos);
            if (eol == std::string::npos)
                break;
            size_t len = std::strtoul(payload.substr(pos, eol - pos).c_str(), nullptr, 16);
            if (len == 0)
                break;
            out.append(payload, eol + 2, len);
            pos = eol + 2 + len + 2;
        }
        payload = out;
    }
    response = payload;
    return true;
}

TwinInfo probe_twin(ITwinTransport &t)
{
    TwinInfo    info;
    info.url = t.url();
    int         st = 0;
    std::string resp, err;
    if (!t.request("GET", "/health", "", st, resp, err)) {
        info.error = err;
        return info;
    }
    if (st != 200) {
        info.error = "GET /health: HTTP " + std::to_string(st);
        return info;
    }
    try {
        auto j            = nlohmann::json::parse(resp);
        info.available    = j.value("ok", false);
        info.version      = j.value("version", "");
        info.machine      = j.value("machine", "");
        info.cad_revision = j.value("cad_revision", "");
    } catch (const std::exception &e) {
        info.error = std::string("GET /health: ") + e.what();
        return info;
    }
    // Does /reachable_path accept the printed part? (FastAPI publishes its models in /openapi.json)
    if (t.request("GET", "/openapi.json", "", st, resp, err) && st == 200) {
        try {
            auto j = nlohmann::json::parse(resp);
            const auto &props = j.at("components").at("schemas").at("PathRequest").at("properties");
            info.path_printed_part = props.contains("printed_part");
        } catch (...) {
        }
    }
    return info;
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r

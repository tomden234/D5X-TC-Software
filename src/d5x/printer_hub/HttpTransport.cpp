// D5XSlicer (D5X-TC) - printer hub (AP2): minimal HTTP/1.1 client for the LAN.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "HttpTransport.hpp"

#include <boost/asio/connect.hpp>
#include <boost/asio/io_context.hpp>
#include <boost/asio/ip/tcp.hpp>
#include <boost/beast/core.hpp>
#include <boost/beast/http.hpp>

#include <nlohmann/json.hpp>

#include <algorithm>
#include <cctype>
#include <cstdio>

namespace Slic3r {
namespace D5X {
namespace hub {

const char *error_kind_name(ErrorKind kind)
{
    switch (kind) {
    case ErrorKind::none: return "none";
    case ErrorKind::bad_url: return "bad_url";
    case ErrorKind::offline: return "offline";
    case ErrorKind::timeout: return "timeout";
    case ErrorKind::http: return "http";
    case ErrorKind::protocol: return "protocol";
    case ErrorKind::refused: return "refused";
    }
    return "unknown";
}

static std::string lower(std::string s)
{
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) { return char(std::tolower(c)); });
    return s;
}

bool parse_url(const std::string &url_in, Url &out, std::string &error)
{
    std::string url = url_in;
    // trim
    while (!url.empty() && std::isspace(static_cast<unsigned char>(url.back())))
        url.pop_back();
    size_t start = 0;
    while (start < url.size() && std::isspace(static_cast<unsigned char>(url[start])))
        ++start;
    url = url.substr(start);
    if (url.empty()) {
        error = "empty address";
        return false;
    }
    std::string rest;
    const size_t sep = url.find("://");
    if (sep == std::string::npos) {
        // "192.168.1.5:7125" -> http
        out.scheme = "http";
        rest       = url;
    } else {
        out.scheme = lower(url.substr(0, sep));
        rest       = url.substr(sep + 3);
    }
    const size_t slash     = rest.find_first_of("/?#");
    std::string  authority = slash == std::string::npos ? rest : rest.substr(0, slash);
    std::string  target    = slash == std::string::npos ? std::string("/") : rest.substr(slash);
    if (const size_t hash = target.find('#'); hash != std::string::npos)
        target = target.substr(0, hash);
    if (target.empty() || target[0] != '/')
        target = "/" + target;
    if (const size_t at = authority.rfind('@'); at != std::string::npos) {
        error = "user names in the address are not supported";
        return false;
    }
    std::string host, port;
    if (!authority.empty() && authority[0] == '[') {
        const size_t close = authority.find(']');
        if (close == std::string::npos) {
            error = "invalid IPv6 address";
            return false;
        }
        host = authority.substr(1, close - 1);
        if (close + 1 < authority.size() && authority[close + 1] == ':')
            port = authority.substr(close + 2);
    } else {
        const size_t colon = authority.rfind(':');
        if (colon != std::string::npos) {
            host = authority.substr(0, colon);
            port = authority.substr(colon + 1);
        } else
            host = authority;
    }
    if (host.empty()) {
        error = "no host in address";
        return false;
    }
    if (port.empty())
        port = (out.scheme == "https" || out.scheme == "wss") ? "443" : "80";
    if (!std::all_of(port.begin(), port.end(), [](unsigned char c) { return std::isdigit(c); }) || port.size() > 5) {
        error = "invalid port";
        return false;
    }
    out.host   = host;
    out.port   = port;
    out.target = target;
    return true;
}

std::string url_origin(const std::string &url)
{
    Url         u;
    std::string err;
    if (!parse_url(url, u, err))
        return {};
    const bool v6 = u.host.find(':') != std::string::npos;
    return u.scheme + "://" + (v6 ? "[" + u.host + "]" : u.host) + ":" + u.port;
}

std::string join_url(const std::string &base, const std::string &path)
{
    std::string b = base;
    while (!b.empty() && b.back() == '/')
        b.pop_back();
    if (path.empty())
        return b;
    return path[0] == '/' ? b + path : b + "/" + path;
}

std::string url_encode(const std::string &value)
{
    std::string out;
    for (unsigned char c : value) {
        if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~')
            out.push_back(char(c));
        else {
            char buf[4];
            std::snprintf(buf, sizeof(buf), "%%%02X", c);
            out += buf;
        }
    }
    return out;
}

std::string error_message_from_body(const std::string &body)
{
    try {
        const auto j = nlohmann::json::parse(body);
        if (j.is_object() && j.contains("error")) {
            const auto &e = j["error"];
            if (e.is_object() && e.contains("message") && e["message"].is_string())
                return e["message"].get<std::string>();
            if (e.is_string())
                return e.get<std::string>();
        }
        if (j.is_object() && j.contains("detail") && j["detail"].is_string())
            return j["detail"].get<std::string>();
    } catch (...) {
    }
    return body.size() > 300 ? body.substr(0, 300) + "..." : body;
}

Result<HttpResponse> BeastHttp::perform(const HttpRequest &req)
{
    namespace asio  = boost::asio;
    namespace beast = boost::beast;
    namespace http  = beast::http;
    using tcp       = asio::ip::tcp;
    using R         = Result<HttpResponse>;

    Url         u;
    std::string err;
    if (!parse_url(req.url, u, err))
        return R::failure(ErrorKind::bad_url, err);
    if (u.scheme != "http")
        return R::failure(ErrorKind::bad_url, "only http:// addresses are supported (local network)");

    const http::verb verb = http::string_to_verb(req.method);
    if (verb == http::verb::unknown)
        return R::failure(ErrorKind::bad_url, "unknown HTTP method " + req.method);

    enum class Stage { resolving, connecting, writing, reading, done };

    asio::io_context                     ioc;
    tcp::resolver                        resolver(ioc);
    beast::tcp_stream                    stream(ioc);
    http::request<http::string_body>     hreq{verb, u.target, 11};
    beast::flat_buffer                   buffer;
    http::response_parser<http::string_body> parser;
    parser.body_limit(std::uint64_t(64) * 1024 * 1024);

    const bool v6 = u.host.find(':') != std::string::npos;
    hreq.set(http::field::host, (v6 ? "[" + u.host + "]" : u.host) + ":" + u.port);
    hreq.set(http::field::user_agent, "D5XSlicer-printer-hub");
    hreq.set(http::field::accept, "application/json, */*");
    for (const auto &h : req.headers)
        hreq.set(h.first, h.second);
    if (!req.body.empty() || verb == http::verb::post) {
        if (!req.content_type.empty())
            hreq.set(http::field::content_type, req.content_type);
        hreq.body() = req.body;
        hreq.prepare_payload();
    }

    Stage             stage    = Stage::resolving;
    bool              finished = false;
    beast::error_code final_ec;

    auto fail = [&](beast::error_code ec) {
        final_ec = ec;
        finished = true;
    };

    resolver.async_resolve(u.host, u.port, [&](beast::error_code ec, tcp::resolver::results_type results) {
        if (ec)
            return fail(ec);
        stage = Stage::connecting;
        stream.expires_after(req.connect_timeout);
        stream.async_connect(results, [&](beast::error_code ec, const tcp::endpoint &) {
            if (ec)
                return fail(ec);
            stage = Stage::writing;
            stream.expires_after(req.timeout);
            http::async_write(stream, hreq, [&](beast::error_code ec, std::size_t) {
                if (ec)
                    return fail(ec);
                stage = Stage::reading;
                stream.expires_after(req.timeout);
                http::async_read(stream, buffer, parser, [&](beast::error_code ec, std::size_t) {
                    if (ec)
                        return fail(ec);
                    stage    = Stage::done;
                    finished = true;
                    beast::error_code ignored;
                    stream.socket().shutdown(tcp::socket::shutdown_both, ignored);
                });
            });
        });
    });

    // Overall cap: the resolver has no timeout of its own.
    ioc.run_for(req.connect_timeout + req.timeout + req.timeout + std::chrono::seconds(1));

    const std::string where = u.host + ":" + u.port;
    if (!finished) {
        if (stage == Stage::resolving || stage == Stage::connecting)
            return R::failure(ErrorKind::offline, "no answer from " + where);
        return R::failure(ErrorKind::timeout, "timeout waiting for " + where);
    }
    if (final_ec) {
        const bool is_timeout = final_ec == beast::error::timeout;
        switch (stage) {
        case Stage::resolving: return R::failure(ErrorKind::offline, "address not found: " + u.host + " (" + final_ec.message() + ")");
        case Stage::connecting:
            return R::failure(ErrorKind::offline, is_timeout ? "no answer from " + where + " (connect timeout)" :
                                                                "cannot connect to " + where + " (" + final_ec.message() + ")");
        default:
            if (is_timeout)
                return R::failure(ErrorKind::timeout, "timeout waiting for " + where);
            if (final_ec == asio::error::connection_reset || final_ec == asio::error::connection_aborted ||
                final_ec == http::error::end_of_stream || final_ec == asio::error::eof)
                return R::failure(ErrorKind::offline, "connection to " + where + " closed (" + final_ec.message() + ")");
            return R::failure(ErrorKind::protocol, "HTTP error with " + where + ": " + final_ec.message());
        }
    }

    HttpResponse resp;
    resp.status = static_cast<int>(parser.get().result_int());
    resp.body   = std::move(parser.get().body());
    if (resp.status >= 400) {
        R r = R::failure(ErrorKind::http, "HTTP " + std::to_string(resp.status) + ": " + error_message_from_body(resp.body), resp.status);
        r.value = std::move(resp); // the hub page gets the printer's own answer as well
        return r;
    }
    return R::success(std::move(resp));
}

std::shared_ptr<IHttp> make_default_http() { return std::make_shared<BeastHttp>(); }

} // namespace hub
} // namespace D5X
} // namespace Slic3r

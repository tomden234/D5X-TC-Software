// D5XSlicer (D5X-TC) - printer hub (AP2): minimal HTTP/1.1 client for the LAN.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Used for Moonraker's REST API and the digital twin service. Plain http:// only: the printer and
// the twin are reached in the local network or on 127.0.0.1 (H4/H5: no access from outside).
// Built on boost::beast like Orca's MoonrakerPrinterAgent, but without the GUI library, so the
// hub core and its tests do not need wxWidgets.
#pragma once

#include "HubCore.hpp"

#include <chrono>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace hub {

struct Url
{
    std::string scheme; // "http" or "ws"
    std::string host;
    std::string port;   // always set (default 80)
    std::string target; // path + query, starts with '/'
};

// Parses http://host[:port][/path][?query] (also ws://). IPv6 literals in brackets are accepted.
bool parse_url(const std::string &url, Url &out, std::string &error);

// "http://host:port" of a URL (no path), or empty if it cannot be parsed.
std::string url_origin(const std::string &url);

// Joins a base URL and a path ("http://a:1/" + "/x" -> "http://a:1/x").
std::string join_url(const std::string &base, const std::string &path);

// Percent-encodes a query parameter value.
std::string url_encode(const std::string &value);

struct HttpRequest
{
    std::string                                      method{"GET"};
    std::string                                      url;
    std::string                                      body;
    std::string                                      content_type;
    std::vector<std::pair<std::string, std::string>> headers;
    std::chrono::milliseconds                        connect_timeout{std::chrono::seconds(3)};
    std::chrono::milliseconds                        timeout{std::chrono::seconds(5)};
};

struct HttpResponse
{
    int         status{0};
    std::string body;
};

// Transport interface, so tests can replace the network.
class IHttp
{
public:
    virtual ~IHttp() = default;
    // Returns ok for any HTTP status < 400. Status >= 400 -> ErrorKind::http with the body in
    // `message` (shortened), the status in `http_status` and the full answer in `value`.
    virtual Result<HttpResponse> perform(const HttpRequest &request) = 0;
};

class BeastHttp : public IHttp
{
public:
    Result<HttpResponse> perform(const HttpRequest &request) override;
};

std::shared_ptr<IHttp> make_default_http();

// Moonraker wraps errors as {"error": {"code": ..., "message": ...}}; returns the message or the
// (shortened) body.
std::string error_message_from_body(const std::string &body);

} // namespace hub
} // namespace D5X
} // namespace Slic3r

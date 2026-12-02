// D5XSlicer (D5X-TC) - 5-axis module: access to the digital twin service (d5x-twin serve).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The twin is a local HTTP service bound to 127.0.0.1 (DT1/DT2, openapi.json). The transport is an
// interface so that tests can replace it; LocalHttpTransport is a minimal HTTP/1.1 client that only
// talks to localhost (no TLS, no proxies, nothing leaves the computer).
#pragma once

#include <string>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

class ITwinTransport
{
public:
    virtual ~ITwinTransport() = default;
    // method "GET" or "POST"; body is JSON (POST). Returns false on transport errors (no connection,
    // timeout); HTTP errors return true with status != 200.
    virtual bool request(const std::string &method, const std::string &path, const std::string &body, int &status,
                         std::string &response, std::string &error) = 0;
    virtual std::string url() const = 0;
};

class LocalHttpTransport : public ITwinTransport
{
public:
    explicit LocalHttpTransport(const std::string &url = "http://127.0.0.1:8765", int timeout_ms = 120000);
    bool        valid() const { return m_valid; }
    std::string url() const override { return m_url; }
    bool        request(const std::string &method, const std::string &path, const std::string &body, int &status,
                        std::string &response, std::string &error) override;

private:
    std::string m_url;
    std::string m_host;
    int         m_port       = 8765;
    int         m_timeout_ms = 120000;
    bool        m_valid      = false;
};

struct TwinInfo
{
    bool        available = false;
    std::string url;
    std::string version;
    std::string machine;
    std::string cad_revision;
    std::string error;
    // true if POST /reachable_path accepts `printed_part` (not in openapi.json of DT2; Schnittstellenwunsch)
    bool path_printed_part = false;
};

TwinInfo probe_twin(ITwinTransport &t);

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r

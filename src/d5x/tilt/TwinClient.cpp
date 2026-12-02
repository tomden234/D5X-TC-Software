// D5XSlicer (D5X-TC) - client of the digital twin service (d5x-twin serve, 127.0.0.1:8765) (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/tilt/TwinClient.hpp"

#include <chrono>
#include <cmath>

#include <curl/curl.h>
#include <nlohmann/json.hpp>

namespace Slic3r {
namespace D5X {

namespace {
size_t write_cb(char *ptr, size_t size, size_t nmemb, void *userdata)
{
    static_cast<std::string *>(userdata)->append(ptr, size * nmemb);
    return size * nmemb;
}

struct CurlGlobal
{
    CurlGlobal() { curl_global_init(CURL_GLOBAL_DEFAULT); }
    ~CurlGlobal() { curl_global_cleanup(); }
};
void curl_global()
{
    static CurlGlobal g;
    (void) g;
}

double round6(double v) { return std::round(v * 1e6) / 1e6; }
} // namespace

TwinClient::TwinClient(std::string base_url, double timeout_s) : m_url(std::move(base_url)), m_timeout(timeout_s)
{
    while (!m_url.empty() && m_url.back() == '/')
        m_url.pop_back();
}

bool TwinClient::get(const std::string &path, std::string &response, std::string &error) const
{
    curl_global();
    CURL *c = curl_easy_init();
    if (!c) {
        error = "curl init failed";
        return false;
    }
    const std::string url = m_url + path;
    curl_easy_setopt(c, CURLOPT_URL, url.c_str());
    curl_easy_setopt(c, CURLOPT_WRITEFUNCTION, write_cb);
    curl_easy_setopt(c, CURLOPT_WRITEDATA, &response);
    curl_easy_setopt(c, CURLOPT_TIMEOUT, 10L);
    curl_easy_setopt(c, CURLOPT_NOPROXY, "127.0.0.1,localhost");
    const CURLcode rc   = curl_easy_perform(c);
    long           code = 0;
    curl_easy_getinfo(c, CURLINFO_RESPONSE_CODE, &code);
    curl_easy_cleanup(c);
    if (rc != CURLE_OK) {
        error = std::string("twin not reachable at ") + url + ": " + curl_easy_strerror(rc);
        return false;
    }
    if (code != 200) {
        error = "twin answered HTTP " + std::to_string(code) + ": " + response.substr(0, 300);
        return false;
    }
    return true;
}

bool TwinClient::post(const std::string &path, const std::string &body, std::string &response, std::string &error) const
{
    curl_global();
    CURL *c = curl_easy_init();
    if (!c) {
        error = "curl init failed";
        return false;
    }
    const std::string  url  = m_url + path;
    struct curl_slist *hdrs = curl_slist_append(nullptr, "Content-Type: application/json");
    curl_easy_setopt(c, CURLOPT_URL, url.c_str());
    curl_easy_setopt(c, CURLOPT_HTTPHEADER, hdrs);
    curl_easy_setopt(c, CURLOPT_POSTFIELDS, body.c_str());
    curl_easy_setopt(c, CURLOPT_POSTFIELDSIZE, long(body.size()));
    curl_easy_setopt(c, CURLOPT_WRITEFUNCTION, write_cb);
    curl_easy_setopt(c, CURLOPT_WRITEDATA, &response);
    curl_easy_setopt(c, CURLOPT_TIMEOUT, long(m_timeout));
    curl_easy_setopt(c, CURLOPT_NOPROXY, "127.0.0.1,localhost");
    const CURLcode rc   = curl_easy_perform(c);
    long           code = 0;
    curl_easy_getinfo(c, CURLINFO_RESPONSE_CODE, &code);
    curl_slist_free_all(hdrs);
    curl_easy_cleanup(c);
    if (rc != CURLE_OK) {
        error = std::string("twin not reachable at ") + url + ": " + curl_easy_strerror(rc);
        return false;
    }
    if (code != 200) {
        error = "twin answered HTTP " + std::to_string(code) + ": " + response.substr(0, 300);
        return false;
    }
    return true;
}

bool TwinClient::health(std::string &version, std::string &error) const
{
    std::string resp;
    if (!get("/health", resp, error))
        return false;
    try {
        const auto j = nlohmann::json::parse(resp);
        version      = j.value("version", std::string("?"));
        return j.value("ok", false);
    } catch (const std::exception &e) {
        error = std::string("invalid /health answer: ") + e.what();
        return false;
    }
}

TwinResult TwinClient::check_path(const std::vector<TwinWaypoint> &path, int tool, double step_mm, bool collision, size_t chunk,
                                  bool stop_at_first) const
{
    TwinResult res;
    const auto t0 = std::chrono::steady_clock::now();
    if (path.empty()) {
        res.available = true;
        res.ok        = true;
        return res;
    }
    chunk = std::max<size_t>(chunk, 2);
    res.ok = true;
    for (size_t start = 0; start < path.size(); start += chunk - 1) {
        const size_t   end = std::min(path.size(), start + chunk);
        nlohmann::json body;
        body["tool"]          = tool;
        body["step"]          = step_mm;
        body["collision"]     = collision;
        body["stop_at_first"] = stop_at_first;
        auto &pts = body["points_bed"] = nlohmann::json::array();
        auto &nrm = body["normals_bed"] = nlohmann::json::array();
        auto &ang = body["bed_angles"] = nlohmann::json::array();
        for (size_t i = start; i < end; ++i) {
            const TwinWaypoint &w = path[i];
            pts.push_back({round6(w.p_bed.x()), round6(w.p_bed.y()), round6(w.p_bed.z())});
            nrm.push_back({round6(w.n_bed.x()), round6(w.n_bed.y()), round6(w.n_bed.z())});
            ang.push_back({round6(w.a), round6(w.b)});
        }
        std::string resp, err;
        if (!post("/reachable_path", body.dump(), resp, err)) {
            res.available = false;
            res.ok        = false;
            res.error     = err;
            return res;
        }
        res.available = true;
        try {
            const auto j = nlohmann::json::parse(resp);
            res.samples += j.value("samples", size_t(0));
            for (const auto &f : j.at("failures")) {
                TwinFailure tf;
                tf.index = start + f.value("segment", size_t(0));
                tf.s     = f.value("s", 0.0);
                const auto &pb = f.at("point_bed");
                tf.p_bed       = Vec3(pb[0].get<double>(), pb[1].get<double>(), pb[2].get<double>());
                for (const auto &r : f.at("reasons")) {
                    tf.codes.push_back(r.value("code", std::string("?")));
                    const std::string d = r.value("detail", std::string());
                    if (!d.empty())
                        tf.detail += (tf.detail.empty() ? "" : "; ") + d;
                }
                res.failures.push_back(tf);
            }
            if (!j.value("ok", false))
                res.ok = false;
        } catch (const std::exception &e) {
            res.ok    = false;
            res.error = std::string("invalid /reachable_path answer: ") + e.what();
            return res;
        }
        if (!res.ok && stop_at_first)
            break;
        if (end == path.size())
            break;
    }
    res.seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    return res;
}

} // namespace D5X
} // namespace Slic3r

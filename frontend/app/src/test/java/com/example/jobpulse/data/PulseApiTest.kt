package com.example.jobpulse.data

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.HttpException
import java.net.SocketTimeoutException

/** Test-only excerpts from the bundled backend export. The app never loads these fixtures. */
class PulseApiTest {
    private val server = MockWebServer()
    private lateinit var api: PulseApi
    private val snapshot = "6c4c647407418afb"
    private val coverage = """"data_from":"2024-01-01","data_through":"2026-11-30""""
    private val testDates = """"test_from":"2026-07-01","test_through":"2026-11-30""""
    private val horizon = """"forecast_date":"2026-12-01","forecast_horizon_days":1"""
    private val alberta = """{"segment_type":"province","segment_id":"AB","name":"Alberta"}"""
    private val ontario = """{"segment_type":"province","segment_id":"ON","name":"Ontario"}"""
    private val managers = """{"segment_type":"occupation","segment_id":"0","name":"Legislative and senior management"}"""
    private val metadata = """{$coverage,"source":"Canada Job Bank",$horizon,$testDates,
        "training_through":"2026-06-30","default_model":"ensemble","snapshot_id":"$snapshot"}"""
    private val score = """{"model":"ensemble","n":3672,"mae":79.95244126,"rmse":542.19770233,
        "wape_pct":28.83971005,"r2":0.27791557,"bias":-34.33117019}"""

    @Before fun start() {
        server.start()
        api = createApi(server.url("/api/v1/").toString())
    }

    @After fun stop() {
        server.shutdown()
    }

    private fun respond(json: String, id: String? = snapshot, status: Int = 200) {
        val reply = MockResponse().setResponseCode(status)
            .setHeader("Content-Type", "application/json").setBody(json)
        if (id != null) reply.setHeader("X-JobPulse-Snapshot", id)
        server.enqueue(reply)
    }

    private suspend fun <T> exchange(path: String, json: String, call: suspend () -> T): T {
        respond(json, if (path == "/health") null else snapshot)
        val result = call()
        val request = server.takeRequest()
        assertEquals("GET", request.method)
        assertEquals(path, request.path)
        return result
    }

    @Test fun statusCatalogAndRankings() = runBlocking {
        assertEquals("ok", exchange("/health", """{"status":"ok"}""") { api.health() }.status)
        assertEquals("ready", exchange("/ready", """{"status":"ready"}""") { api.ready() }.status)
        assertEquals(snapshot, exchange("/api/v1/metadata", metadata) { api.metadata() }.snapshotId)

        val provinces = exchange("/api/v1/provinces", "[$alberta]") { api.provinces() }
        assertEquals("AB", provinces.single().segmentId)
        val jobs = exchange("/api/v1/occupations", "[$managers]") { api.occupations() }
        assertEquals("0", jobs.single().segmentId)

        val dashboard = exchange(
            "/api/v1/dashboard",
            """{$coverage,"raw_rows":2673581,"postings":2549649,"vacancies":3900059,
                "days":1065,"province_count":13,"occupation_count":11,"postings_without_province":706}"""
        ) { api.dashboard() }
        assertEquals(706L, dashboard.postingsWithoutProvince)
        val places = exchange(
            "/api/v1/dashboard/top-provinces?limit=1",
            """{$coverage,"items":[{"postings":794057,"vacancies":1116898,"market":$ontario}]}"""
        ) { api.topProvinces(1) }
        assertEquals("Ontario", places.items.single().market.name)
        val groups = exchange(
            "/api/v1/dashboard/top-occupations?limit=13",
            """{$coverage,"items":[{"postings":851219,"vacancies":1267210,
                "market":{"segment_type":"occupation","segment_id":"6","name":"Sales and service"}}]}"""
        ) { api.topOccupations() }
        assertEquals(1267210L, groups.items.single().vacancies)
    }

    @Test fun analyticsKeepDateBoundsAndNullableSalaryIds() = runBlocking {
        val date = "2026-11-30"
        val bounds = """"start_date":"$date","end_date":"$date""""
        val trend = exchange(
            "/api/v1/demand/province/QC?interval=daily&start_date=$date&end_date=$date",
            """{"market":{"segment_type":"province","segment_id":"QC","name":"Québec"},
                "interval":"daily",$bounds,"points":[{"postings":307,"vacancies":625,$bounds}]}"""
        ) { api.demand("province", "QC", "daily", date, date) }
        assertEquals("Québec", trend.market.name)
        assertEquals(625L, trend.points.single().vacancies)
        val pay = exchange(
            "/api/v1/salaries/education",
            """{$coverage,"dimension":"education","currency":"CAD","basis":"annual_full_time_equivalent",
                "items":[{"segment_id":null,"name":"No degree, certificate or diploma",
                "postings_with_salary":203169,"p25":36400.0,"median":41600.0,"p75":52208.0}]}"""
        ) { api.salaries("education") }
        assertNull(pay.items.single().segmentId)
        assertEquals(41600.0, pay.items.single().median, 0.0)
    }

    @Test fun forecastsDistinguishUnknownOutcomesFromObservedCounts() = runBlocking {
        val info = """"data_through":"2026-11-30",$horizon,"actual_vacancies":null"""
        val forecast = exchange(
            "/api/v1/forecasts/province/ON?model=ensemble",
            """{$info,"market":$ontario,"model":"ensemble","predicted_vacancies":1127.141583}"""
        ) { api.forecast("province", "ON", "ensemble") }
        assertNull(forecast.actualVacancies)
        assertEquals(1127.141583, forecast.predictedVacancies, 0.0)
        val comparison = exchange(
            "/api/v1/forecasts/compare?segment_type=occupation&segment_id=0",
            """{$info,"market":$managers,"estimates":[{"model":"ensemble","predicted_vacancies":8.786965}]}"""
        ) { api.compareForecasts("occupation", "0") }
        assertNull(comparison.actualVacancies)
        assertEquals("ensemble", comparison.estimates.single().model)

        val date = "2026-09-01"
        val test = exchange(
            "/api/v1/forecasts/history?segment_type=province&segment_id=ON&model=lstm_plus" +
                "&start_date=$date&end_date=$date",
            """{"market":$ontario,"model":"lstm_plus","start_date":"$date","end_date":"$date",
                "points":[{"forecast_date":"$date","actual_vacancies":1416,"predicted_vacancies":1022.93505859375}]}"""
        ) { api.history("province", "ON", "lstm_plus", date, date) }
        assertEquals(1416L, test.points.single().actualVacancies)
    }

    @Test fun scoresUseOptionalFiltersWithoutNullStrings() = runBlocking {
        val models = exchange(
            "/api/v1/models",
            """[{"id":"ensemble","name":"Combined forecast","is_default":true}]"""
        ) { api.models() }
        assertTrue(models.single().isDefault)
        val pooled = exchange(
            "/api/v1/models/metrics?model=ensemble",
            """{"segment_type":null,"segment_id":null,$testDates,"metrics":$score}"""
        ) { api.metrics("ensemble") }
        assertNull(pooled.segmentId)
        assertNull(pooled.segmentType)
        val local = exchange(
            "/api/v1/models/metrics?model=ensemble&segment_type=province&segment_id=QC",
            """{"segment_type":"province","segment_id":"QC",$testDates,
                "metrics":{"model":"ensemble","n":153,"mae":429.98914102,"rmse":1940.72558056,
                "wape_pct":44.01117104,"r2":-0.02891203,"bias":-247.70588416}}"""
        ) { api.metrics("ensemble", "province", "QC") }
        assertEquals(-0.02891203, local.metrics.r2!!, 0.0)
        val comparison = exchange("/api/v1/models/comparison", """{$testDates,"metrics":[$score]}""") {
            api.compareModels()
        }
        assertEquals(pooled.metrics, comparison.metrics.single())
    }

    @Test fun zeroAndUnavailableMetricsStayDistinct() {
        val metrics = Json.decodeFromString<Metrics>(
            """{"model":"ensemble","n":1,"mae":0,"rmse":0,"wape_pct":null,"r2":null,"bias":0}"""
        )
        assertNull(metrics.r2)
        assertNull(metrics.wapePct)
        assertEquals(0.0, metrics.rmse, 0.0)
    }

    @Test fun nullMissingAndEmptyResponsesNeverProduceData() = runBlocking {
        for (invalid in listOf("null", "{}", """{"postings":null}""")) {
            respond(invalid)
            assertTrue(runCatching { api.dashboard() }.exceptionOrNull() is SerializationException)
        }
        respond("", status = 204)
        assertTrue(runCatching { api.dashboard() }.isFailure)
        respond("[]")
        assertTrue(api.occupations().isEmpty())
    }

    @Test fun dataFromDifferentExportsCannotBeCombined() = runBlocking {
        respond(metadata)
        api.metadata()
        respond("[$alberta]", id = "changed")
        assertTrue(runCatching { api.provinces() }.exceptionOrNull() is SnapshotChangedException)
        respond(metadata.replace(snapshot, "changed"))
        assertTrue(runCatching { api.metadata() }.exceptionOrNull() is SnapshotChangedException)
        respond("[$alberta]", id = null)
        assertTrue(runCatching { api.provinces() }.isFailure)
    }

    @Test fun downtimeAndInvalidFiltersSurfaceUsefulErrors() = runBlocking {
        respond(
            """{"error":{"code":"data_unavailable","message":"The JobPulse data is not ready.","fields":[]}}""",
            id = null, status = 503
        )
        val unavailable = runCatching { api.ready() }.exceptionOrNull() as HttpException
        assertTrue(apiError(unavailable).contains("not ready"))
        val reason = "Check parameter names, allowed values and date format."
        respond(
            """{"error":{"code":"invalid_parameters","message":"$reason","fields":[]}}""",
            id = null, status = 422
        )
        val invalid = runCatching { api.demand("province", "ON", "invalid") }.exceptionOrNull() as HttpException
        assertEquals(reason, apiError(invalid))
        assertTrue(apiError(SocketTimeoutException()).contains("too long"))
    }
}

package com.example.jobpulse

import com.example.jobpulse.data.Market
import com.example.jobpulse.ui.matches
import org.junit.Assert.*
import org.junit.Test

class SelectionTest {
    @Test fun datesAreInclusiveAndClipped() {
        assertEquals("2024-02-29", startBound("2024-01-01", "2024-03-01", 2))
        assertEquals("2024-01-01", startBound("2024-01-01", "2024-01-15", 30))
        assertNull(startBound("2024-01-01", "2024-01-15", null))
    }

    @Test fun marketSearchAcceptsAccentsAndPreservesStringIds() {
        assertTrue(Market("province","QC","Québec").matches("quebec"))
        val group = Market("occupation","0","Senior management")
        assertTrue(group.matches("0"))
        assertEquals("occupation/0",group.key)
        assertNotEquals(group.key, Market("province","0","Example").key)
    }
}

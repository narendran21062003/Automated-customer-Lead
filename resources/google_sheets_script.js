/**
 * LEAD INTELLIGENCE ENGINE v3.0 - GOOGLE SHEETS SYNC SCRIPT
 * 
 * 1. Open Google Sheets.
 * 2. Go to Extensions > App Script.
 * 3. Paste this code and click 'Save'.
 * 4. Click 'Deploy' > 'New Deployment'.
 * 5. Select type 'Web App'.
 * 6. Set 'Execute as' to 'Me'.
 * 7. Set 'Who has access' to 'Anyone'.
 * 8. COPY the 'Web App URL' and paste it into the Dashboard sidebar.
 */

function doPost(e) {
  try {
    var data = JSON.parse(e.postData.contents);
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();

    // Security: Mandatory check for SYNC_TOKEN in Script Properties
    var SECRET_TOKEN = PropertiesService.getScriptProperties().getProperty('SYNC_TOKEN');
    if (!SECRET_TOKEN) {
      return ContentService.createTextOutput("Error: SYNC_TOKEN not configured in Script Properties. Security bypass blocked.").setMimeType(ContentService.MimeType.TEXT);
    }
    if (!data._sync_token || data._sync_token !== SECRET_TOKEN) {
      return ContentService.createTextOutput("Unauthorized: Invalid or missing sync token").setMimeType(ContentService.MimeType.TEXT);
    }

    var keysMap = [
      "id", "business_name", "address", "rating", "website_url", "email", "phone",
      "industry_vertical", "location", "search_keyword", "search_url", "raw_address",
      "page_title", "meta_description", "has_analytics", "has_contact_form", "has_whatsapp",
      "has_booking", "has_cart", "has_blog", "is_mobile_friendly", "has_ssl",
      "social_links", "found_email", "review_snippets", "aspect_scores",
      "primary_pain_point", "targeted_aspect", "dri_score", "dri_label", "dri_breakdown",
      "lead_score", "lead_heat",
      "gap_analysis", "dri_narrative", "deep_crawl_data", "deep_crawl_score",
      "crm_status", "notes"
    ];

    if (sheet.getLastRow() === 0) {
      var initialHeaders = keysMap.map(function (k) { return k.toUpperCase().replace(/_/g, " "); });
      if (initialHeaders.length > sheet.getMaxColumns()) {
        sheet.insertColumnsAfter(sheet.getMaxColumns(), initialHeaders.length - sheet.getMaxColumns());
      }
      sheet.appendRow(initialHeaders);
      sheet.getRange(1, 1, 1, initialHeaders.length).setFontWeight("bold").setBackground("#f3f3f3");
    }

    // Map data to the correct columns dynamically using strict schema
    var row = [];
    for (var i = 0; i < keysMap.length; i++) {
      var val = data[keysMap[i]];
      // Convert nested objects/arrays to strings
      if (typeof val === 'object' && val !== null) {
        val = JSON.stringify(val);
      }
      row.push(val === undefined || val === null ? "" : val);
    }

    sheet.appendRow(row);
    return ContentService.createTextOutput("Success").setMimeType(ContentService.MimeType.TEXT);

  } catch (err) {
    return ContentService.createTextOutput("Error: " + err.message).setMimeType(ContentService.MimeType.TEXT);
  }
}

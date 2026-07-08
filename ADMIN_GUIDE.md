# Administrator Guide

## Version 1.0.0
## Last Updated: 2026-08-06

# Table of Contents
1. [Introduction](#1-introduction)
2. [Getting Started as an Administrator](#2-getting-started-as-an-administrator)
3. [User and Role Management](#3-user-and-role-management)
4. [Document Management](#4-document-management)
5. [Configuration and Settings](#5-configuration-and-settings)
6. [Monitoring and Analytics](#6-monitoring-and-analytics)
7. [System Maintenance](#7-system-maintenance)
8. [Security and Compliance](#8-security-and-compliance)
9. [Troubleshooting Common Issues](#9-troubleshooting-common-issues)
10. [Backup and Disaster Recovery](#10-backup-and-disaster-recovery)
11. [Working with Logs and Diagnostics](#11-working-with-logs-and-diagnostics)
12. [Best Practices and Recommendations](#12-best-practices-and-recommendations)
13. [Glossary of Administrative Terms](#13-glossary-of-administrative-terms)
14. [Appendix: Quick Reference Commands](#14-appendix-quick-reference-commands)
15. [Contact Information and Support](#15-contact-information-and-support)

---

## 1. Introduction

This guide is designed for administrators responsible for managing, configuring, and maintaining the CampusAtlas system. It provides detailed instructions for performing administrative tasks, ensuring system stability, and optimizing performance.

### 1.1 Scope
This guide covers the administrative functions available in CampusAtlas v1.0.0, including user management, document handling, system configuration, monitoring, backup, and troubleshooting.

### 1.2 Audience
- System administrators
- IT support staff
- University personnel responsible for managing the CampusAtlas platform
- Anyone with administrative access to the CampusAtlas system

### 1.3 Document Conventions
- **Bold** text indicates user interface elements (buttons, menus, etc.)
- `Monospace` text indicates commands, file paths, or code snippets
- *Italic* text indicates emphasis or introduces new terms
- ▶️ indicates a step in a procedure
- ⚠️ indicates a warning or important note
- 💡 indicates a tip or best practice

---

## 2. Getting Started as an Administrator

### 2.1 Prerequisites
Before accessing the admin portal, ensure you have:
- A valid university administrator account with the `admin` role assigned
- Multi-factor authentication (MFA) configured for your account (if required)
- Access to the university network or approved VPN connection
- A supported web browser (Chrome, Firefox, Safari, or Edge, latest versions)

### 2.2 Accessing the Admin Portal
1. Navigate to: https://campusatlas.university.edu/admin
   - Note: Some institutions may use a custom domain (e.g., atlas.university.edu)
2. Enter your university username and password
3. Complete the multi-factor authentication prompt
4. You will be redirected to the admin dashboard

### 2.3 First-Time Login and Setup
Upon first login as an administrator:
1. ▶️ Review and accept the Administrator Terms of Use
2. ▶️ Set your notification preferences (email, in-app, etc.)
3. ▶️ Configure your dashboard layout (optional)
4. ▶️ Review the system health overview
5. ▶️ Familiarize yourself with the navigation menu

### 2.4 Navigating the Admin Dashboard
The admin dashboard provides an overview of system health and quick access to key functions:
- **Header:** Navigation menu, system status indicators, user profile
- **Left Sidebar:** Main navigation sections (Dashboard, Users, Documents, Settings, Monitoring, Logs)
- **Main Panel:** Overview widgets and detailed views based on selected section
- **Right Sidebar (collapsible):** Quick actions, alerts, and notifications
- **Footer:** Version information, links to documentation, and support

---

## 3. User and Role Management

### 3.1 Understanding Roles
CampusAtlas uses role-based access control (RBAC) with four primary roles:
- **Admin:** Full access to all features, including system configuration and user management
- **Faculty:** Access to document upload, administrative dashboard (view-only), and advanced search
- **Student:** Standard query and response capabilities, document search within permissions
- **Staff:** Similar to faculty but with department-specific permissions (varies by institution)

### 3.2 Managing User Accounts
User accounts are primarily synchronized with the university's directory service (e.g., Active Directory, LDAP):
- ▶️ Automatic synchronization occurs every hour
- ▶️ New users appear in the system after their first successful login
- ▶️ Deactivated users in the directory are automatically restricted in CampusAtlas
- ▶️ Manual account creation is discouraged but possible for special cases (see Appendix)

### 3.3 Role Assignment and Permissions
Roles are assigned based on directory attributes:
- ▶️ `admin` role: Assigned to members of designated admin groups in the directory
- ▶️ `faculty` role: Assigned based on faculty status in HR/student information systems
- ▶️ `student` role: Assigned based on enrollment status
- ▶️ `staff` role: Assigned based on employee status
- ▶️ Custom role mappings can be configured in Settings → Authentication → Role Mapping

### 3.4 Temporary Access and Guest Accounts
For visitors or short-term collaborators:
1. ▶️ Navigate to Users → Manage Users
2. ▶️ Click "Create Temporary Account"
3. ▶️ Enter the user's information and select an expiration date (max 90 days)
4. ▶️ Assign appropriate role and permissions
5. ▶️ Share the generated credentials with the user
6. ▶️ Accounts automatically expire and are deleted on the specified date

### 3.5 Account Deactivation and Deletion
- ▶️ To deactivate a user: Navigate to Users → Manage Users → Select user → Click "Deactivate"
- ▶️ Deactivated users cannot log in but their data is retained for 90 days
- ▶️ To delete a user: Use the "Delete" action (permanently removes all associated data)
- ▶️ Note: Deletion is irreversible and should only be done in accordance with data retention policies

---

## 4. Document Management

### 4.1 Uploading Documents
Administrators can upload documents to enhance the knowledge base.

#### 4.1.1 Supported File Types and Size Limits
- **Supported Formats:** PDF, DOCX, DOC, TXT, RTF
- **Maximum File Size:** 50 MB per file
- **Recommended:** Text-based PDFs (not scanned images) for optimal processing
- ⚠️ Scanned PDFs require OCR processing, which may reduce accuracy

#### 4.1.2 Step-by-Step Upload Process
1. ▶️ Navigate to Documents → Upload Document
2. ▶️ Click "Browse" or drag and drop your file into the upload area
3. ▶️ Wait for the file to upload and validate (checks for viruses and file type)
4. ▶️ Enter metadata:
   - **Title:** Document title (auto-filled from filename, editable)
   - **Description:** Brief summary of content
   - **Department:** Associated academic or administrative department
   - **Access Level:** Public, Restricted (faculty/staff only), or Confidential (admin only)
   - **Tags:** Keywords for improved searchability (separated by commas)
5. ▶️ Click "Start Processing" to begin ingestion

#### 4.1.3 Bulk Upload Procedures
For uploading multiple documents:
1. ▶️ Prepare a ZIP file containing the documents (max 100 MB)
2. ▶️ Navigate to Documents → Bulk Upload
3. ▶️ Upload the ZIP file
4. ▶️ Select whether to extract and process each file individually
5. ▶️ Assign default metadata (can be overridden per file after upload)
6. ▶️ Click "Process All" to begin ingestion

#### 4.1.4 Upload Validation and Error Handling
- ▶️ The system validates files for viruses, malware, and file type
- ▶️ Invalid files are rejected with an error message
- ▶️ Common errors:
  - "File type not supported": Ensure file is PDF, DOCX, etc.
  - "File exceeds size limit": Reduce file size or split document
  - "Potential threat detected": Contact security team for review
  - "Duplicate document": A document with the same hash already exists

### 4.2 Document Metadata and Tagging
Proper metadata improves searchability and relevance.

#### 4.2.1 Adding Descriptions, Departments, and Tags
- ▶️ **Description:** Write a 1-2 sentence summary focusing on key topics
- ▶️ **Department:** Select from predefined list or add new (requires admin approval)
- ▶️ **Tags:** Use specific, relevant terms (e.g., "financial aid", "CS101", "graduation requirements")

#### 4.2.2 Setting Access Levels
- **Public:** Accessible to all authenticated users
- **Restricted:** Accessible only to faculty and staff (or custom role)
- **Confidential:** Accessible only to administrators
- ▶️ Access level can be changed after upload via Document Properties

#### 4.2.3 Version Control for Updated Documents
When replacing an existing document:
1. ▶️ Navigate to the document in the inventory
2. ▶️ Click "Upload New Version"
3. ▶️ Upload the updated file
4. ▶️ The system preserves the original for 30 days before deletion
5. ▶️ All links and citations automatically point to the latest version

### 4.3 Document Lifecycle Management

#### 4.3.1 Viewing Document Inventory
- ▶️ Navigate to Documents → Manage Documents
- ▶️ Use filters to narrow results (status, department, date, etc.)
- ▶️ Sort by clicking column headers
- ▶️ Pagination controls for large inventories

#### 4.3.2 Checking Processing Status
Each document shows one of these statuses:
- **Pending:** Waiting to be processed
- **Processing:** Being ingested (chunking, embedding, indexing)
- **Indexed:** Successfully added to the searchable knowledge base
- **Failed:** Processing encountered an error (click for details)
- **Deletion Queued:** Marked for removal (awaiting cleanup)

#### 4.3.3 Re-indexing Documents
To re-index a document (e.g., after configuration changes):
1. ▶️ Navigate to Documents → Manage Documents
2. ▶️ Select the document(s) to re-index
3. ▶️ Click "Actions" → "Re-index Selected"
4. ▶️ Confirm the action (this will temporarily remove the document from search)
5. ▶️ Monitor status until processing completes

#### 4.3.4 Deleting or Archiving Documents
- ▶️ **Delete:** Permanently removes the document and all associated data
- ▶️ **Archive:** Moves document to cold storage (retains metadata but removes from search)
- ▶️ To archive: Select document → Actions → Archive
- ▶️ Archived documents can be restored via Documents → Archived Documents

### 4.4 Document Search and Retrieval (Admin View)
Administrators have enhanced search capabilities:
- ▶️ Access via Documents → Search Documents
- ▶️ See internal metadata (processing timestamps, chunk counts, etc.)
- ▶️ View embedding quality metrics (if enabled)
- ▶️ Export search results as CSV or JSON
- ▶️ Perform bulk operations on search results (re-index, delete, change access)

---

## 5. Configuration and Settings

### 5.1 General Settings
Access via Settings → General

#### 5.1.1 Customizing the Welcome Message
- ▶️ Edit the text displayed on the login page and home screen
- ▶️ Supports basic HTML for formatting (limited to <p>, <strong>, <em>, <br>)
- ▶️ Example: "Welcome to <strong>CampusAtlas</strong> - Your AI Knowledge Assistant"

#### 5.1.2 Setting Default Language and Timezone
- ▶️ **Language:** Sets the default interface language (currently only English supported)
- ▶️ **Timezone:** Used for timestamps in logs and reports (select from list)

#### 5.1.3 Configuring Session Timeout
- ▶️ **Idle Timeout:** Minutes of inactivity before automatic logout (default: 60)
- ▶️ **Absolute Timeout:** Maximum session length regardless of activity (default: 8 hours)
- ▶️ ⚠️ Shorter timeouts improve security but may inconvenience users

### 5.2 Authentication Settings
Access via Settings → Authentication

#### 5.2.1 Managing SSO Providers (SAML, OAuth)
- ▶️ View currently configured identity providers
- ▶️ Add new SAML or OAuth provider by providing metadata URL or manual configuration
- ▶️ Test connection before saving
- ▶️ Set default provider for automatic redirect

#### 5.2.2 Password Policy Configuration
- ▶️ **Minimum Length:** Default 8 characters (adjustable)
- ▶️ **Require Numbers:** Toggle on/off
- ▶️ **Require Special Characters:** Toggle on/off
- ▶️ **Prevent Reuse:** Number of previous passwords to remember (default: 5)
- ▶️ **Maximum Age:** Days before password must be changed (default: 90)
- ▶️ Note: These policies apply only to local accounts; SSO relies on identity provider

#### 5.2.3 Multi-Factor Authentication (MFA) Settings
- ▶️ **Enforce MFA:** Require MFA for all users or specific roles
- ▶️ **Allowed Methods:** Authenticator apps (TOTP), SMS, email codes
- ▶️ **Grace Period:** Days allowed to set up MFA after enforcement (default: 7)
- ▶️ **Recovery Codes:** Generate and distribute backup codes

### 5.3 Content and Search Settings
Access via Settings → Search

#### 5.3.1 Adjusting Relevance Ranking Parameters
- ▶️ **BM25 k1:** Term frequency saturation (default: 1.2)
- ▶️ **BM25 b:** Length normalization (default: 0.75)
- ▶️ **Embedding Weight:** Balance between keyword and vector search (0.0-1.0, default: 0.3)
- ▶️ ⚠️ Changes require re-indexing of all documents for full effect

#### 5.3.2 Configuring Synonym Dictionaries
- ▶️ Upload custom synonym files (one synonym per line, format: word => synonym1,synonym2)
- ▶️ Example: "exam => test, assessment, quiz"
- ▶️ Apply to specific fields (title, content, tags) or globally
- ▶️ Requires re-indexing to take effect

#### 5.3.3 Setting Maximum Result Counts
- ▶️ **Results per Page:** Default 10 (adjustable 5-50)
- ▶️ **Maximum Total Results:** Default 100 (adjustable 50-500)
- ▶️ Higher values may impact performance on large datasets

#### 5.3.4 Enabling/Disabling Specific Features
- ▶️ **Streaming Responses:** Toggle real-time typing effect
- ▶️ **Document Upload:** Enable/disable for faculty/staff roles
- ▶️ **Saved Queries:** Allow users to save and re-use queries
- ▶️ **Follow-up Questions:** Enable contextual conversation memory
- ▶️ **Advanced Syntax:** Allow Boolean operators and field-specific search

### 5.4 Notification and Alert Settings
Access via Settings → Notifications

#### 5.4.1 Configuring Email Templates
- ▶️ Edit templates for system notifications (password reset, account alerts, etc.)
- ▶️ Insert variables using {{variable_name}} syntax
- ▶️ Preview before saving

#### 5.4.2 Setting Up Alert Thresholds
- ▶️ Configure thresholds for system alerts (CPU, memory, error rates, etc.)
- ▶️ Define severity levels (info, warning, critical)
- ▶️ Set notification channels for each severity

#### 5.4.3 Integrating with Slack/MS Teams for Notifications
- ▶️ Provide webhook URL for Slack channel or MS Teams connector
- ▶️ Select which alert severities to send to the integration
- ▶️ Test connection before saving

### 5.5 API and Integration Settings
Access via Settings → API

#### 5.5.1 Managing API Keys and Credentials
- ▶️ View existing API keys (masked for security)
- ▶️ Generate new API key for internal or trusted integrations
- ▶️ Set expiration date and permissions (read-only, read-write)
- ▶️ Revoke compromised keys immediately

#### 5.5.2 Setting API Rate Limits and Quotas
- ▶️ **Requests per Minute:** Default 60 (adjustable per API key)
- ▶️ **Concurrent Requests:** Default 10
- ▶️ **Burst Allowance:** Default 20 (allows short spikes)
- ▶️ ⚠️ Exceeding limits returns HTTP 429 (Too Many Requests)

### 5.6 Data Retention and Archiving Policies
Access via Settings → Data Management

#### 5.6.1 Configuring Data Retention Periods
- ▶️ **Conversation Logs:** Default 30 days (then anonymized)
- ▶️ **Uploaded Documents:** Default indefinite (until user deletion)
- ▶️ **Audit Logs:** Default 365 days
- ▶️ **System Metrics:** Default 90 days (aggregated)
- ▶️ **Backup Files:** Default 30 days (full), 365 days (monthly)

#### 5.6.2 Setting Up Automated Archiving
- ▶️ Enable automatic archiving of old logs and metrics
- ▶️ Define archive location (internal storage or external mount)
- ▶️ Set compression level (default: gzip)

#### 5.6.3 Managing Backup Schedules
- ▶️ View current backup schedule (full, incremental, logs)
- ▶️ Modify frequency and retention
- ▶️ Initiate manual backup
- ▶️ Verify backup integrity

---

## 6. Monitoring and Analytics

### 6.1 Accessing Usage Dashboards
Access via Monitoring → Dashboards

#### 6.1.1 Real-Time User Activity
- ▶️ Active users map (geolocation based on IP, anonymized)
- ▶️ Current sessions and average session duration
- ▶️ Queries per minute and peak usage times
- ▶️ Most active features (query, upload, admin)

#### 6.1.2 Daily/Weekly/Monthly Reports
- ▶️ Pre-built reports for key metrics
- ▶️ Custom date range selection
- ▶️ Export as PDF, CSV, or Excel

#### 6.1.3 Popular Queries and Topics
- ▶️ Word cloud of frequent search terms
- ▶️ Top 10 queries by volume
- ▶️ Trending topics (week-over-week change)
- ▶️ Zero-result queries (indicating knowledge gaps)

#### 6.1.4 Document Upload and Processing Metrics
- ▶️ Uploads per day and success rate
- ▶️ Average processing time per document
- ▶️ Failure reasons breakdown
- ▶️ Knowledge base growth over time

### 6.2 Setting Up Custom Reports
Access via Monitoring → Custom Reports

#### 6.2.1 Defining Report Filters and Metrics
- ▶️ Select data source (usage logs, document metrics, etc.)
- ▶️ Apply filters (date, user role, department, etc.)
- ▶️ Choose metrics to include (counts, averages, percentages)
- ▶️ Group by dimensions (e.g., day of week, department)

#### 6.2.2 Scheduling automated report delivery
- ▶️ Set report to run daily, weekly, or monthly
- ▶️ Specify recipient email list
- ▶️ Choose delivery format (PDF, CSV, email body)
- ▶️ Enable/disable report as needed

#### 6.2.3 Exporting Data for External Analysis
- ▶️ Click "Export Raw Data" on any dashboard or report
- ▶️ Choose format: CSV, JSON, or Parquet
- ▶️ Select date range and filters
- ▶️ Data is pseudonymized (PII removed) per privacy policy

### 6.3 API Access for Custom Dashboards
- ▶️ Internal analytics API available for authorized integrations
- ▶️ Requires API key with analytics:read permission
- ▶️ Endpoints documented at /api/docs/analytics
- ▶️ Rate limits apply (see Section 5.5.2)

---

## 7. System Maintenance

### 7.1 Viewing System Health and Status
Access via Monitoring → System Health

#### 7.1.1 Service Availability Indicators
- ▶️ Color-coded status for each service (green=healthy, yellow=degraded, red=down)
- ▶️ Services monitored: NGINX, Frontend, Backend, Worker, PostgreSQL, Redis, Qdrant, Temporal
- ▶️ Click service for detailed metrics and logs

#### 7.1.2 Resource Utilization (CPU, Memory, Disk, Network)
- ▶️ Real-time gauges and historical charts
- ▶️ Per-container and host-level views
- ▶️ Set custom alert thresholds (Section 5.4.2)

#### 7.1.3 Dependency Health (Database, Redis, Qdrant, etc.)
- ▶️ Database: Connection pool usage, query performance, replication lag
- ▶️ Redis: Memory usage, hit rate, eviction count
- ▶️ Qdrant: Vector count, query latency, disk usage
- ▶️ Temporal: Workflow processing rate, queue depth, history size

### 7.2 Managing Background Processes
Access via Monitoring → Background Processes

#### 7.2.1 Monitoring Worker Queue and Processing Rates
- ▶️ Ingestion queue depth and processing rate
- ▶️ Average time per document type
- ▶️ Failed jobs and retry counts
- ▶️ Manual retry or skip options for stuck jobs

#### 7.2.2 Restarting Services (if necessary)
- ▶️ Navigate to Monitoring → Service Management
- ▶️ Select service to restart (frontend, backend, worker, etc.)
- ▶️ Confirm restart (brief service interruption expected)
- ▶️ Monitor health checks to confirm successful restart

#### 7.2.3 Viewing and Managing Scheduled Jobs
- ▶️ View cron jobs for backups, log rotation, maintenance tasks
- ▶️ Enable/disable individual jobs
- ▶️ View last run status and next scheduled time
- ▶️ Manual trigger for testing

### 7.3 Log Management
Access via Monitoring → Log Management

#### 7.3.1 Accessing Application and Audit Logs
- ▶️ Select log type: application, audit, access, error
- ▶️ Choose service (frontend, backend, worker, etc.)
- ▶️ Set time range and search filters
- ▶️ View logs in real-time or historical mode

#### 7.3.2 Filtering and Searching Logs
- ▶️ Full-text search with regex support
- ▶️ Filter by log level (error, warn, info, debug)
- ▶️ Filter by specific fields (trace_id, user_id, endpoint)
- ▶️ Save frequent searches as presets

#### 7.3.3 Configuring Log Retention and Rotation
- ▶️ Access via Settings → Data Management → Log Retention
- ▶️ Set retention period for each log type
- ▶️ Configure rotation size (default: 100 MB)
- ▶️ Enable compression for rotated logs

#### 7.3.4 Exporting Logs for Investigation
- ▶️ Select logs and time range
- ▶️ Choose format: plain text, JSON, or CSV
- ▶️ Optionally include metadata fields
- ▶️ Exported logs are security-reviewed before download

---

## 8. Security and Compliance

### 8.1 Reviewing Security Events and Alerts
Access via Security → Events

#### 8.1.1 Failed Login Attempts and Brute Force Protection
- ▶️ View failed login attempts by IP and username
- ▶️ Brute force detection: >5 failures from same IP in 5 minutes triggers alert
- ▶️ Auto-block IPs after 10 failures (configurable)
- ▶️ View blocked IPs and unblock manually if needed

#### 8.1.2 Privilege Escalation Attempts
- ▶️ Logs of attempts to access admin endpoints without sufficient privileges
- ▶️ Includes endpoint accessed and user role
- ▶️ Triggers immediate security alert

#### 8.1.3 Suspicious Activity Patterns
- ▶️ Unusual query patterns (potential data harvesting)
- ▶️ High-frequency requests from single user
- ▶️ Access to restricted documents outside normal patterns
- ▶️ Geolocation anomalies (impossible travel)

### 8.2 Managing API Access and Tokens
Access via Security → API Management

#### 8.2.1 Generating and Revoking API Keys for Integrations
- ▶️ Same as Section 5.5.1 but with security-focused view
- ▶️ Audit log shows when keys were created, last used, and by whom
- ▶️ Set automatic expiration for temporary integrations

#### 8.2.2 Setting API Rate Limits and Quotas
- ▶️ Same as Section 5.5.2 but with security monitoring
- ▶️ View rate limit violations in real-time
- ▶️ Temporarily increase limits for legitimate spikes

### 8.3 Data Privacy and Protection
Access via Security → Privacy

#### 8.3.1 Responding to Data Subject Requests (Access, Erasure, etc.)
- ▶️ **Access Request:** Generate report of all stored personal data for a user
- ▶️ **Erasure Request:** Delete all personal data (subject to legal holds)
- ▶️ **Rectification Request:** Allow user to correct inaccurate data
- ▶️ **Portability Request:** Provide data in machine-readable format
- ▶️ All requests are tracked and audited

#### 8.3.2 Exporting User Data for Compliance Audits
- ▶️ Select date range and user criteria
- ▶️ Choose data types to include (conversations, uploads, settings, etc.)
- ▶️ Generate encrypted export package
- ▶️ Notify legal/compliance team when ready

#### 8.3.3 Ensuring Proper Data Handling in Logs and Backups
- ▶️ Configure log redaction patterns (Section 5.4.1 templates)
- ▶️ Verify backup encryption and access controls
- ▶️ Regular audit of data handling procedures

#### 8.3.4 Data Processing Impact Assessments (DPIA)
- ▶️ Template available for new features or data flows
- ▶️ Required before implementing significant changes
- ▶️ Reviewed by privacy officer and legal team

### 8.4 Coordinating with Security Team
- ▶️ **Reporting Security Concerns:** Use the "Report Security Issue" button in the footer
- ▶️ **Incident Response Participation:** Join the #security-warroom channel during incidents
- ▶️ **Regular Briefings:** Attend monthly security sync meetings
- ▶️ **Vulnerability Disclosure:** Follow responsible disclosure policy

---

## 9. Troubleshooting Common Issues

### 9.1 Authentication and Login Problems

#### 9.1.1 Users Unable to Log In
- ▶️ Verify user account exists and is active in directory
- ▶️ Check for account lockout due to failed attempts
- ▶️ Confirm MFA is configured correctly (if required)
- ▶️ Test with incognito/private browser to rule out cookie issues
- ▶️ Check authentication logs for specific error codes

#### 9.1.2 MFA or SSO Issues
- ▶️ For MFA: Verify time synchronization on authenticator device
- ▶️ For SSO: Check identity provider logs for authentication failures
- ▶️ Test SAML metadata exchange or OAuth token validation
- ▶️ Temporarily bypass SSO for emergency access (if configured)

#### 9.1.3 Session Timeout Complaints
- ▶️ Review current timeout settings (Section 5.1.3)
- ▶️ Consider if legitimate use case requires longer sessions
- ▶️ Implement "remember me" functionality for low-risk actions (if needed)
- ▶️ Educate users on saving work before timeout

### 9.2 Document Processing Issues

#### 9.2.1 Upload Failures or Rejections
- ▶️ Check file type and size against allowed limits
- ▶️ Validate document is not corrupted or encrypted
- ▶️ Review upload logs for virus scan or validation errors
- ▶️ Try uploading a different document to isolate issue

#### 9.2.2 Stuck or Failed Processing Jobs
- ▶️ Navigate to Documents → Manage Documents → Filter by status "Failed" or "Pending"
- ▶️ Click on document for detailed error message
- ▶️ Common causes: OCR failure, encoding issues, insufficient resources
- ▶️ Manual retry after fixing root cause (if possible)
- ▶️ Contact support for persistent failures

#### 9.2.3 Documents Not Appearing in Search Results
- ▶️ Verify document status is "Indexed" (not pending or failed)
- ▶️ Check access level restrictions (user may not have permission)
- ▶️ Test search with exact title or unique phrase from document
- ▶️ Re-index document to refresh search index

### 9.3 Performance and Responsiveness

#### 9.3.1 Slow Response Times
- ▶️ Check system resource utilization (CPU, memory, disk, network)
- ▶️ Review recent deployments or configuration changes
- ▶️ Examine slow query logs (backend) and slow request logs (frontend)
- ▶️ Consider peak usage times and implement user education

#### 9.3.2 High Error Rates
- ▶️ Check error logs for patterns (same endpoint, same error code)
- ▶️ Review recent changes that could introduce bugs
- ▶️ Verify dependent services are healthy (database, cache, etc.)
- ▶️ Consider rolling back recent changes if errors are new

#### 9.3.3 Resource Utilization Spikes
- ▶️ Identify which service or process is consuming resources
- ▶️ Check for runaway processes or memory leaks
- ▶️ Review scheduled jobs that may be consuming excess resources
- ▶️ Consider scaling resources or optimizing inefficient processes

### 9.4 Integration and API Problems

#### 9.4.1 Authentication Failures for API Clients
- ▶️ Verify API key is valid and not expired
- ▶️ Check that the key has appropriate permissions for the requested action
- ▶️ Confirm client is sending key in correct header (Authorization: Bearer <key>)
- ▶️ Review API access logs for failed attempts

#### 9.4.2 Incorrect Response Formats
- ▶️ Validate client is setting correct Accept header (application/json)
- ▶️ Check API version compatibility (if using versioned endpoints)
- ▶️ Review API documentation for expected response structure
- ▶️ Test with curl or Postman to isolate client vs server issue

#### 9.4.3 Rate Limiting Errors
- ▶️ Review current rate limit settings for the API key
- ▶️ Check if legitimate usage pattern requires limit adjustment
- ▶️ Implement client-side backoff and retry logic
- ▶️ Consider distributing load across multiple API keys if needed

### 9.5 Administrative Function Issues

#### 9.5.1 Dashboard Not Loading Correctly
- ▶️ Clear browser cache and hard refresh (Ctrl+Shift+R)
- ▶️ Try different browser to isolate client-side issue
- ▶️ Check console for JavaScript errors (F12 → Console tab)
- ▶️ Verify user has admin role and necessary permissions

#### 9.5.2 Unable to Save Settings Changes
- ▶️ Verify you have permission to modify the specific setting
- ▶️ Check for validation errors (fields highlighted in red)
- ▶️ Review audit log for denied modification attempts
- ▶️ Try changing one setting at a time to isolate problematic field

#### 9.5.3 User Management Interface Errors
- ▶️ Confirm directory synchronization is functioning
- ▶️ Check for recent schema changes in university directory
- ▶️ Verify LDAP/AD connection settings if applicable
- ▶️ Contact directory services team for underlying issues

---

## 10. Backup and Disaster Recovery

### 10.1 Overview of Backup Strategy
CampusAtlas employs a 3-2-1 backup strategy:
- **3** copies of data (production + 2 backups)
- **2** different media types (disk + cloud/object storage)
- **1** offsite backup (geographically separate location)

#### 10.1.1 What Is Included in Backups
- **Database:** PostgreSQL dump (logical backup) + WAL archives
- **Vector Database:** Qdrant snapshots (binary backup of vectors and index)
- **Cache:** Redis RDB dump (point-in-time snapshot)
- **Storage:** Uploads directory (user-uploaded documents)
- **Configuration:** System configuration files and environment variables
- **Logs:** Application and audit logs (optional, based on policy)

#### 10.1.2 Backup Frequency and Retention Policy
| Backup Type | Frequency | Retention |
|-------------|-----------|-----------|
| Full Backup | Daily | 30 days |
| Incremental | Every 4 hours | 14 days |
| Log Backup | Hourly | 7 days |
| Monthly Full | First of month | 365 days |
| Annual Full | January 1 | 7 years (for compliance) |

### 10.2 Performing Manual Backups
Access via Maintenance → Backups or use command line:

#### 10.2.1 Using the Backup Script
1. ▶️ SSH into the backup server or use the admin script interface
2. ▶️ Run: `/opt/campusatlas/scripts/backup.ps1 --type full`
3. ▶️ Specify additional options:
   - `--include-logs`: Include application logs in backup
   - `--compression-level`: Set compression (1-9, default: 6)
   - `--destination`: Override default backup location
4. ▶️ Monitor progress via console output or log file
5. ▶️ Verify completion via success email or log entry

#### 10.2.2 Verifying Backup Integrity
- ▶️ Automatic verification runs after each backup
- ▶️ Manual verification: `/opt/campusatlas/scripts/verify_backup.sh <backup_id>`
- ▶️ Checks: File integrity, encryption, and basic validity
- ▶️ For database: `pg_restore --list` to verify dump contents
- ▶️ For Qdrant: Snapshot restoration to temporary instance and health check
- ▶️ For Redis: `redis-check-rdb` to validate dump file

### 10.3 Restoring from Backup
Access via Maintenance → Restore or use command line:

#### 10.3.1 Step-by-Step Restore Procedure
1. ▶️ Determine what needs to be restored (full system or specific component)
2. ▶️ Select appropriate backup from the backup inventory
3. ▶️ Ensure target environment is prepared (same or compatible version)
4. ▶️ Stop CampusAtlas services on target environment
5. ▶️ Restore each component in order:
   - ▶️ **PostgreSQL:** `pg_restore --clean --if-exists --dbname=campusatlas <backup_file>`
   - ▶️ **Qdrant:** Stop service, copy snapshot to storage directory, start service
   - ▶️ **Redis:** Stop service, replace dump file, start service
   - ▶️ **Uploads:** Extract archive to uploads directory, preserve permissions
   - ▶️ **Configuration:** Replace config files and restart services
6. ▶️ Start CampusAtlas services and verify health
7. ▶️ Perform smoke tests to confirm functionality

#### 10.3.2 Validating Restored Data
- ▶️ Run built-in validation scripts: `/opt/campusatlas/scripts/validate_restore.sh`
- ▶️ Check document counts match between source and backup
- ▶️ Test sample queries to ensure search functionality
- ▶️ Verify user authentication and role assignments
- ▶️ Confirm administrative functions work correctly

### 10.4 Disaster Recovery Scenarios

#### 10.4.1 Full System Restore from Scratch
- ▶️ Used when entire production environment is lost
- ▶️ Requires: Bare metal or VMs with compatible OS and dependencies
- ▶️ Steps:
  1. ▶️ Provision infrastructure (servers, network, storage)
  2. ▶️ Install base dependencies (Docker, etc.)
  3. ▶️ Restore configuration files from latest backup
  4. ▶️ Restore each data component (database, Qdrant, Redis, uploads)
  5. ▶️ Start services and verify functionality
  6. ▶️ Update DNS and load balancer to point to recovered environment

#### 10.4.2 Partial Recovery (e.g., Database Only)
- ▶️ Used when only specific component fails
- ▶️ Examples:
  - ▶️ Database corruption: Restore only PostgreSQL from latest backup
  - ▶️ Qdrant disk failure: Restore Qdrant snapshot and restart service
  - ▶️ Accidental deletion: Restore specific uploads directory from backup
- ▶️ Follow component-specific restore procedures above
- ▶️ Validate before returning to production

#### 10.4.3 Testing Recovery Procedures
- ▶️ **Schedule:** Quarterly full restore test, monthly component tests
- ▶️ **Procedure:**
  1. ▶️ Isolate test environment from production
  2. ▶️ Restore latest backup to test environment
  3. ▶️ Run validation script and smoke tests
  4. ▶️ Document any issues and update runbook
  5. ▶️ Clean up test environment after test
- ▶️ ⚠️ Never test recovery procedures on production environment

---

## 11. Working with Logs and Diagnostics

### 11.1 Enabling Debug Logging (Temporarily)
- ▶️ Access via Settings → Logging → Debug Level
- ▶️ Select service(s) to enable debug logging (frontend, backend, worker, etc.)
- ▶️ Set duration (automatically reverts after 1 hour, 4 hours, or 24 hours)
- ▶️ ⚠️ Debug logging can significantly increase log volume and impact performance
- ▶️ Only enable when troubleshooting specific issues and disable promptly

### 11.2 Collecting Diagnostic Information for Support
When contacting support for complex issues, collect:
1. ▶️ System overview: `Monitoring → System Health` (screenshot)
2. ▶️ Recent logs: `Monitoring → Log Management` (last 2 hours, error level)
3. ▶️ Configuration export: `Settings → Advanced → Export Configuration`
4. ▶️ Diagnostic bundle: `Support → Generate Diagnostic Bundle` (includes logs, configs, system info)
5. ▶️ Timestamps: Note exact time when issue occurred (include timezone)

### 11.3 Interpreting Common Error Messages
- **"Database connection failed":** Check PostgreSQL service status and network connectivity
- **"Redis connection timeout:** Verify Redis service and password in backend.env
- **"Qdrant unavailable":** Confirm Qdrant service is running and accessible on port 6333
- **"Worker not processing":** Check Temporal service and workflow queue depth
- **"Invalid JWT token":** Verify backend clock synchronization and JWT secret consistency
- **"Blob upload failed":** Check uploads directory permissions and available disk space

### 11.4 Using the Health Check Endpoints
Access via command line or browser for quick checks:
- ▶️ `curl -s http://localhost:8000/health` → Should return `{"status":"ok"}`
- ▶️ `curl -s http://localhost:8000/health/live` → Includes version and uptime
- ▶️ `curl -s http://localhost:8000/ready` → Checks dependencies (more comprehensive)
- ▶️ `curl -s http://localhost:8000/metrics` → Prometheus metrics endpoint
- ▶️ `curl -s http://localhost:8000/admin/system/health` → Detailed admin health check
- ▶️ `curl -s http://localhost:8000/admin/system/metrics` → Live metrics snapshot
- ▶️ `curl -s http://localhost:8000/admin/system/alerts` → Current alert status

---

## 12. Best Practices and Recommendations

### 12.1 Regular Maintenance Schedule
#### Daily
- ▶️ Review system health dashboard for alerts or degradations
- ▶️ Check backup success status from previous night
- ▶️ Review security events for failed login attempts or suspicious activity

#### Weekly
- ▶️ Run verification scripts on backups (sample)
- ▶️ Review log retention and archive old logs if needed
- ▶️ Check for and apply security updates to host OS and dependencies
- ▶️ Review user account provisioning and deprovisioning reports
- ▶️ Test restore procedure for non-critical component (e.g., logs)

#### Monthly
- ▶️ Perform full backup restore test to isolated environment
- ▶️ Review and optimize database indexes and queries
- ▶️ Audit administrative actions and configuration changes
- ▶️ Review data retention policies and adjust if needed
- ▶️ Conduct phishing awareness training for administrators
- ▶️ Check SSL/TLS certificate expiration and renew if needed

#### Quarterly
- ▶️ Review architecture and scaling needs based on usage trends
- ▶️ Update disaster recovery runbook and test procedures
- ▶️ Evaluate third-party services and licenses for renewal
- ▶️ Conduct tabletop exercise for incident response
- ▶️ Review accessibility compliance and user feedback

### 12.2 Security Hygiene
#### 12.2.1 Regularly Reviewing Access Logs
- ▶️ Set up daily summary report of authentication events
- ▶️ Investigate any failed login attempts for valid accounts
- ▶️ Monitor for logins from unusual geographies or times
- ▶️ Report anomalies to security team immediately

#### 12.2.2 Rotating API Keys and Credentials
- ▶️ Schedule rotation of all API keys every 90 days
- ▶️ Immediately rotate keys if compromise is suspected
- ▶️ Use automated rotation for service-to-service accounts where possible
- ▶️ Maintain inventory of where keys are used

#### 12.2.3 Conducting Periodic Permission Audits
- ▶️ Quarterly review of role assignments in directory vs CampusAtlas
- ▶️ Check for over-privileged service accounts
- ▶️ Validate principle of least privilege for integrations
- ▶️ Document any exceptions and obtain approval

### 12.3 Performance Optimization
#### 12.3.1 Monitoring and Adjusting Cache Sizes
- ▶️ Monitor Redis hit rate and eviction rate
- ▶️ Increase maxmemory if hit rate consistently below 80%
- ▶️ Consider partitioning cache by function if workload allows
- ▶️ Review Qdrant memory usage and adjust indexing parameters if needed

#### 12.3.2 Reviewing and Optimizing Database Queries
- ▶️ Enable pg_stat_statements to track query performance
- ▶️ Identify slow queries (>100ms) and frequent queries
- ▶️ Work with development team to optimize problematic queries
- ▶️ Consider adding indexes for frequently filtered columns

#### 12.3.3 Ensuring Adequate Resource Allocation
- ▶️ Review resource utilization trends over time
- ▶️ Plan for growth: add 20% headroom for peak usage
- ▶️ Consider horizontal scaling (more instances) before vertical scaling
- ▶️ Monitor for resource contention between services

### 12.4 Change Management
#### 12.4.1 Staging Updates Before Production
- ▶️ All changes must be tested in staging environment first
- ▶️ Staging should mirror production as closely as possible
- ▶️ Use feature flags for risky changes to enable gradual rollout
- ▶️ Monitor staging for at least 24 hours before promoting to production

#### 12.4.2 Communicating Planned Maintenance to Users
- ▶️ Provide at least 48 hours notice for planned maintenance
- ▶️ Use in-app banner, email announcement, and status page updates
- ▶️ Clearly state expected duration and impact
- ▶️ Provide workaround or alternative if available

#### 12.4.3 Documenting Configuration Changes
- ▶️ All configuration changes must be tracked in version control
- ▶️ Use change ticket number in commit message for auditability
- ▶️ Review changes with another administrator before applying (four-eyes principle)
- ▶️ Maintain changelog of significant configuration changes

---

## 13. Glossary of Administrative Terms

- **API Key:** A unique code used to authenticate and authorize API requests
- **Audit Log:** Chronological record of system activities for security and compliance
- **Authentication:** Process of verifying the identity of a user or system
- **Authorization:** Process of determining what an authenticated user is allowed to do
- **Backup:** Copy of data stored separately for recovery in case of data loss
- **Brute Force Attack:** Attempt to gain access by trying many password combinations
- **Cluster:** Group of connected computers working together as a single system
- **Configuration Management:** Process of maintaining computer systems in a desired state
- **Data Retention Policy:** Policy defining how long data is kept before deletion
- **Disaster Recovery (DR):** Process of restoring normal operations after a catastrophic event
- **ETL:** Extract, Transform, Load - process for preparing data for use in a database
- **Failover:** Automatic switch to a redundant system upon failure
- **Firewall:** Network security system that monitors and controls incoming/outgoing traffic
- **Horizontal Scaling:** Adding more instances of a service to distribute load
- **Incident Response:** Organized approach to addressing and managing security breaches
- **Load Balancer:** Device that distributes network traffic across multiple servers
- **Log Aggregation:** Collection of logs from multiple sources into a central system
- **Maintenance Window:** Scheduled period for performing system updates and maintenance
- **Multi-Factor Authentication (MFA):** Authentication method requiring two or more verification factors
- **Network Segmentation:** Practice of splitting a computer network into subnetworks
- **Privilege Escalation:** Act of exploiting a vulnerability to gain elevated access
- **Quality of Service (QoS):** Mechanism to manage network resources by setting priorities
- **Rate Limiting:** Controlling the rate of requests sent or received by a network interface
- **Redundancy:** Duplication of critical components to increase reliability
- **Restoration:** Process of returning data or system to a previous state after data loss
- **Role-Based Access Control (RBAC):** Restricting system access based on user roles
- **Service Level Agreement (SLA):** Commitment between service provider and client
- **Single Point of Failure (SPOF):** Part of a system that, if fails, stops the entire system
- **Snapshot:** Point-in-time copy of data, often used for backup purposes
- **SSL/TLS:** Protocols for encrypting information sent over the internet
- **Vertical Scaling:** Increasing the capacity of existing hardware or software
- **Vulnerability:** Weakness in a system that can be exploited to cause harm
- **WAL (Write-Ahead Logging):** Method of providing atomicity and durability in databases
- **Zero Trust:** Security model requiring strict identity verification for every person and device

---

## 14. Appendix: Quick Reference Commands

### 14.1 Docker and Container Management Commands
```bash
# List all running containers
docker ps

# View logs for a specific service
docker logs campusatlas-backend

# Restart a service
docker restart campusatlas-worker

# Enter a running container shell
docker exec -it campusatlas-frontend /bin/sh

# View resource usage
docker stats

# Clean up unused containers, images, and networks
docker system prune -a
```

### 14.2 Database Maintenance Commands
```bash
# Connect to PostgreSQL
psql -h postgres -U campusatlas -d campusatlas

# Check database size
SELECT pg_size_pretty(pg_database_size('campusatlas'));

# List active connections
SELECT * FROM pg_stat_activity;

# Check replication status (if applicable)
SELECT * FROM pg_stat_replication;

# Vacuum and analyze tables
VACUUM ANALYZE;
```

### 14.3 Cache Management Commands
```bash
# Connect to Redis
redis-cli -h redis -a ${REDIS_PASSWORD}

# Check memory usage
INFO memory

# View hit rate
INFO stats

# Clear cache (use with caution!)
FLUSHALL

# Monitor commands in real time
MONITOR
```

### 14.4 Log Retrieval Commands
```bash
# Follow logs in real time
docker-compose logs -f backend

# Get last 100 lines of logs
docker-compose logs --tail=100 backend

# Grep logs for specific error
docker-compose logs backend | grep "error"

# Export logs to file
docker-compose logs --timestamps --tail=1000 backend > backend.log
```

### 14.5 Backup and Restore Script Usage
```bash
# Perform full backup
/opt/campusatlas/scripts/backup.ps1 --type full

# Perform incremental backup
/opt/campusatlas/scripts/backup.ps1 --type incremental

# Verify backup integrity
/opt/campusatlas/scripts/verify_backup.sh <backup_id>

# Restore full system
/opt/campusatlas/scripts/restore.ps1 --type full --backup-id <backup_id>

# Restore specific component
/opt/campusatlas/scripts/restore.ps1 --component postgres --backup-id <backup_id>

# Validate after restore
/opt/campusatlas/scripts/validate_restore.sh
```

---

## 15. Contact Information and Support

### 15.1 Internal Support Channels
#### 15.1.1 Platform Support Team
- **Email:** platform-support@university.edu
- **Slack:** @platform-support (in #campusatlas-platform channel)
- **Phone:** (555) 234-5678 (Mon-Fri, 8am-6pm)
- **Escalation:** For critical issues, contact @platform-oncall in Slack

#### 15.1.2 Escalation Procedures
1. ▶️ First-line support: Platform Support Team
2. ▶️ Second-line support: Platform Engineering Lead
3. ▶️ Third-line support: Architecture and Security Lead
4. ▶️ Executive escalation: Chief Technology Officer
- ▶️ Response times: Initial response within 15 minutes for P0/P1 issues
- ▶️ Resolution targets: P0 ≤4 hours, P1 ≤1 business day, P2 ≤3 business days

#### 15.1.3 Documentation and Knowledge Base Links
- ▶️ Internal Admin Wiki: https://wiki.university.edu/display/CAMPUSATLAS/Admin
- ▶️ API Documentation: https://api.university.edu/campusatlas/docs
- ▶️ Runbooks and Playbooks: https://runbooks.university.edu/campusatlas
- ▶️ Security Policies: https://security.university.edu/policies/campusatlas
- ▶️ Compliance Resources: https://compliance.university.edu/campusatlas

### 15.2 Vendor or Third-Party Support (if applicable)
- ▶️ **PostgreSQL:** EnterpriseDB Support (contract #EDB-CA-2026-001)
- ▶️ **Redis:** Redis Labs Support (contract #RL-CA-2026-002)
- ▶️ **Qdrant:** Qdrant Inc. Support (contract #QD-CA-2026-003)
- ▶️ **Temporal:** Temporal Technologies Support (contract #TT-CA-2026-004)
- ▶️ **Docker:** Docker Enterprise Support (contract #DE-CA-2026-005)

### 15.3 Feedback and Improvement Suggestions
- ▶️ **Administrator Feedback:** Use the "Admin Feedback" button in the footer
- ▶️ **Feature Requests:** Submit via https://ideas.university.edu/campusatlas/admin
- ▶️ **Bug Reports:** Report via internal bug tracker (Jira project: CA-ADMIN)
- ▶️ **Documentation Issues:** Edit directly in the wiki or email docs@university.edu
- ▶️ **Security Concerns:** Email security@university.edu or use the secure reporting portal

--- 
*© 2026 University Name. All rights reserved.*
*This document is subject to change without notice.* 
*For the most up-to-date version, visit: https://campusatlas.university.edu/help/admin-guide*
# Browse resources locally

1. Launch `gui4aws`. Choose **Robotocore** in **Target** and wait for the emulator to start. Docker must be running.
2. Open **Demo → Seed demo resources**. Use **Ctrl+L** to focus **Find service or resource type**, enter `Aurora Clusters`, then press **Enter**.
3. Select a cluster. **Details** shows its fields and **Instances** lists its members. Choose **Create Snapshot**, enter a snapshot identifier, and select **Review**. Check the source cluster, snapshot name, target, and region before selecting **Create Snapshot**.
4. Find **ECS Services**. Use the **Cluster** selector to choose which services to load. **Find in these rows** searches the loaded data. Turn on **Advanced filter** to enter a JMESPath expression.

Use **Show output and history** for request results and raw JSON. **Script Editor** records successful operations. **Diagnostics** contains emulator logs, the request queue, and the cache. Open **Connection settings** to change execution mode, partition, endpoint URL, or network settings.

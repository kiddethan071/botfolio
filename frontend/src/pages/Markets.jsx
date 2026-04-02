import Layout from '../components/Layout.jsx'
import WatchlistCharts from '../components/WatchlistCharts.jsx'

export default function Markets() {
  return (
    <Layout>
      <h1 className="text-xl font-semibold text-dk-text mb-6">Markets</h1>
      <WatchlistCharts />
    </Layout>
  )
}
